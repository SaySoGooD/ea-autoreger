from __future__ import annotations

import asyncio
from urllib.parse import quote, unquote, urlparse

from adapter.proxy_adapter.proxy_adapter_constants import PROXY_SCHEMES
from application.dto.proxy_dto import ProxyDTO
from application.interfaces.i_proxy_repository import IProxyRepository
from main.config import Settings


class InMemoryProxyRepository(IProxyRepository):
    def __init__(self, settings: Settings) -> None:
        self.path = settings.proxies_path
        self._stored: list[ProxyDTO] = []
        self._free: asyncio.Queue[ProxyDTO] = asyncio.Queue()
        self._lock = asyncio.Lock()

    def load_proxies(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("", encoding="utf-8")
        self._stored = []
        self._free = asyncio.Queue()
        for raw in self.path.read_text(encoding="utf-8").splitlines():
            line = raw.strip().lstrip("\ufeff")
            if not line:
                continue
            proxy = self._parse_proxy_line(line)
            self._stored.append(proxy)
            self._free.put_nowait(proxy)
        if not self._stored:
            raise RuntimeError(f"proxy list is empty: {self.path}")

    def save_proxies(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        body = "\n".join(self._format_proxy_line(proxy) for proxy in self._stored)
        if body:
            body += "\n"
        self.path.write_text(body, encoding="utf-8")

    def list_countries(self) -> list[str]:
        countries: list[str] = []
        seen: set[str] = set()
        for proxy in self._stored:
            code = proxy.country.strip().upper()
            if not code or code in seen:
                continue
            seen.add(code)
            countries.append(code)
        return countries

    async def acquire_proxy(self, country: str) -> ProxyDTO:
        async with self._lock:
            if self._free.empty():
                raise RuntimeError("no free proxies")
            wanted = country.strip().upper()
            skipped: list[ProxyDTO] = []
            try:
                while not self._free.empty():
                    proxy = self._free.get_nowait()
                    if proxy.country.strip().upper() == wanted:
                        return proxy
                    skipped.append(proxy)
                raise RuntimeError(f"no free proxy for country={country}")
            finally:
                for item in skipped:
                    self._free.put_nowait(item)

    async def release_proxy(self, proxy: ProxyDTO) -> None:
        async with self._lock:
            await self._free.put(proxy)

    async def discard_proxy(self, proxy: ProxyDTO) -> None:
        async with self._lock:
            self._stored = [item for item in self._stored if item != proxy]

    def _parse_proxy_line(self, line: str) -> ProxyDTO:
        try:
            url, country = line.rsplit(None, 1)
        except ValueError as exc:
            raise RuntimeError(f"proxy line must be '<url> <country>': {line}") from exc
        parsed = urlparse(url)
        if not parsed.hostname or parsed.port is None or parsed.scheme not in PROXY_SCHEMES:
            raise RuntimeError(f"invalid proxy url: {line}")
        username = unquote(parsed.username) if parsed.username else None
        password = unquote(parsed.password) if parsed.password else None
        return ProxyDTO(
            host=parsed.hostname,
            port=parsed.port,
            country=country,
            scheme=parsed.scheme,
            username=username,
            password=password,
        )

    def _format_proxy_line(self, proxy: ProxyDTO) -> str:
        if proxy.username:
            auth = f"{quote(proxy.username, safe='')}:{quote(proxy.password or '', safe='')}@"
        else:
            auth = ""
        return f"{proxy.scheme}://{auth}{proxy.host}:{proxy.port} {proxy.country}"
