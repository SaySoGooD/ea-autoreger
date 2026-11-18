from __future__ import annotations

import json
import logging
import re
import threading
import time
from dataclasses import asdict
from urllib.parse import parse_qs, quote, urljoin, urlparse

import httpx

from adapter.adapter_constants import SECRET_FIELDS, SIGNIN_URL, SNIPPET_TOKENS
from application.dto.http_response_dto import HttpResponseDTO
from application.dto.http_session_dto import HttpCookieDTO, HttpSessionDTO
from application.dto.proxy_dto import ProxyDTO
from application.interfaces.i_http_adapter import IHttpAdapter
from application.interfaces.i_useragent_generator import IUserAgentGenerator
from main.config import Settings

log = logging.getLogger("ea.register")
_JSONL_LOCK = threading.Lock()


class HttpxHttpAdapter(IHttpAdapter):
    def __init__(self, settings: Settings, useragent_generator: IUserAgentGenerator) -> None:
        self.settings = settings
        self.useragent_generator = useragent_generator

    async def open_http_session(self, proxy: ProxyDTO) -> HttpSessionDTO:
        user_agent = self.useragent_generator.generate_user_agent()
        log.info("user_agent %s", user_agent)
        log.info("proxy_applied host=%s port=%s country=%s", proxy.host, proxy.port, proxy.country)
        return HttpSessionDTO(proxy=proxy, user_agent=user_agent, cookies=(), url="")

    async def send_get(
        self,
        session: HttpSessionDTO,
        url: str,
        params: dict | None = None,
        headers: dict | None = None,
    ) -> tuple[HttpSessionDTO, HttpResponseDTO]:
        return await self._send_request(session, "GET", url, params=params, headers=headers)

    async def send_post(
        self,
        session: HttpSessionDTO,
        url: str,
        data: dict | None = None,
        headers: dict | None = None,
    ) -> tuple[HttpSessionDTO, HttpResponseDTO]:
        return await self._send_request(session, "POST", url, data=data, headers=headers)

    async def send_ajax(
        self,
        session: HttpSessionDTO,
        path: str,
        referer: str,
        params: dict | None = None,
        data: dict | None = None,
    ) -> tuple[HttpSessionDTO, dict]:
        url = urljoin(SIGNIN_URL, path)
        headers = {
            "accept": "application/json, text/javascript, */*; q=0.01",
            "x-requested-with": "XMLHttpRequest",
            "referer": referer,
        }
        if data is None:
            session, resp = await self.send_get(session, url, params=params, headers=headers)
        else:
            session, resp = await self.send_post(
                session,
                url,
                data=data,
                headers={
                    **headers,
                    "content-type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "origin": "https://signin.ea.com",
                },
            )
        try:
            payload = json.loads(resp.text)
        except Exception:
            payload = {"raw": resp.text}
        return session, payload

    def parse_query_param(self, url: str, name: str) -> str:
        return parse_qs(urlparse(url).query).get(name, [""])[0]

    def extract_html_snippet(self, html: str) -> str:
        text = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.I)
        text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.I)
        text = re.sub(r"<[^>]+>", "\n", text)
        lines = [re.sub(r"\s+", " ", part).strip() for part in text.splitlines()]
        keep = [
            line
            for line in lines
            if any(token in line.lower() for token in SNIPPET_TOKENS)
        ]
        return " | ".join(keep[:12])

    async def save_session(self, session: HttpSessionDTO, name: str) -> None:
        path = self._session_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(session), ensure_ascii=False, indent=2), encoding="utf-8")
        log.info("session_saved name=%s path=%s url=%s", name, path.name, session.url)

    async def load_session(self, session: HttpSessionDTO, name: str) -> tuple[HttpSessionDTO, HttpResponseDTO]:
        raw = json.loads(self._session_path(name).read_text(encoding="utf-8"))
        proxy_raw = raw.get("proxy")
        loaded = HttpSessionDTO(
            proxy=ProxyDTO(**proxy_raw) if proxy_raw else session.proxy,
            user_agent=raw.get("user_agent") or session.user_agent,
            cookies=tuple(HttpCookieDTO(**item) for item in raw.get("cookies") or ()),
            url=raw.get("url") or "",
        )
        log.info("session_loaded name=%s url=%s", name, loaded.url)
        return await self.send_get(loaded, loaded.url)

    async def _send_request(
        self,
        session: HttpSessionDTO,
        method: str,
        url: str,
        params: dict | None = None,
        data: dict | None = None,
        headers: dict | None = None,
    ) -> tuple[HttpSessionDTO, HttpResponseDTO]:
        started = time.perf_counter()
        fields = params or data or {}
        self._write_event("request", method=method, url=url, fields=self._redact_secrets(fields))
        async with httpx.AsyncClient(
            headers={
                "user-agent": session.user_agent,
                "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "accept-language": "en-US,en;q=0.9",
            },
            cookies=self._cookies_to_httpx(session.cookies),
            proxy=self._proxy_url(session.proxy),
            follow_redirects=True,
            timeout=self.settings.timeout,
            trust_env=False,
        ) as client:
            resp = await client.request(method, url, params=params, data=data, headers=headers)
            next_session = HttpSessionDTO(
                proxy=session.proxy,
                user_agent=session.user_agent,
                cookies=self._cookies_from_httpx(client.cookies),
                url=str(resp.url),
            )
            result = HttpResponseDTO(url=next_session.url, status=resp.status_code, text=resp.text)
        self._write_event(
            "response",
            status=result.status,
            url=result.url,
            elapsed_ms=round((time.perf_counter() - started) * 1000),
        )
        return next_session, result

    def _cookies_from_httpx(self, cookies: httpx.Cookies) -> tuple[HttpCookieDTO, ...]:
        dumped: list[HttpCookieDTO] = []
        for cookie in cookies.jar:
            dumped.append(
                HttpCookieDTO(
                    name=cookie.name,
                    value=cookie.value or "",
                    domain=cookie.domain or "",
                    path=cookie.path or "/",
                )
            )
        return tuple(dumped)

    def _cookies_to_httpx(self, cookies: tuple[HttpCookieDTO, ...]) -> httpx.Cookies:
        jar = httpx.Cookies()
        for cookie in cookies:
            jar.set(cookie.name, cookie.value, domain=cookie.domain, path=cookie.path)
        return jar

    def _session_path(self, name: str):
        safe = "".join(ch if ch.isalnum() or ch in "._-@" else "_" for ch in name)
        return self.settings.sessions_dir / f"{safe}.json"

    def _proxy_url(self, proxy: ProxyDTO) -> str:
        if proxy.username:
            auth = f"{quote(proxy.username, safe='')}:{quote(proxy.password or '', safe='')}@"
        else:
            auth = ""
        return f"{proxy.scheme}://{auth}{proxy.host}:{proxy.port}"

    def _write_event(self, message: str, **payload) -> None:
        path = self.settings.jsonl_path
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"message": message, **payload}, ensure_ascii=False, default=str) + "\n"
        with _JSONL_LOCK:
            with path.open("a", encoding="utf-8") as fh:
                fh.write(line)
        extra = " ".join(f"{key}={value}" for key, value in payload.items() if key != "body")
        log.info("%s %s", message, extra)

    def _redact_secrets(self, data: dict) -> dict:
        return {key: "<redacted>" if key.lower() in SECRET_FIELDS else value for key, value in data.items()}
