from __future__ import annotations

import logging
from urllib.parse import quote

import httpx

from adapter.proxy_adapter.proxy_adapter_constants import PROXY_CHECK_URL, PROXY_SCHEMES, SOCKS_SCHEMES
from application.dto.proxy_dto import ProxyDTO
from main.config import Settings

log = logging.getLogger("ea.register")


class ProxyChecker:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def check_proxy(self, proxy: ProxyDTO) -> None:
        self._validate_proxy(proxy)
        url = self._build_proxy_url(proxy)
        try:
            async with httpx.AsyncClient(proxy=url, timeout=self.settings.timeout, trust_env=False) as client:
                response = await client.get(PROXY_CHECK_URL)
        except Exception as exc:
            raise RuntimeError(f"proxy check failed host={proxy.host} scheme={proxy.scheme}") from exc
        if response.status_code != 200 or not response.text.strip():
            raise RuntimeError(f"proxy check rejected status={response.status_code} host={proxy.host}")
        log.info("proxy_check_ok host=%s scheme=%s ip=%s", proxy.host, proxy.scheme, response.text.strip())

    def _validate_proxy(self, proxy: ProxyDTO) -> None:
        if proxy.scheme not in PROXY_SCHEMES:
            raise RuntimeError(f"unsupported proxy scheme: {proxy.scheme}")
        if not proxy.host or not proxy.port or not proxy.country:
            raise RuntimeError("proxy host, port or country is empty")
        if proxy.scheme in SOCKS_SCHEMES and proxy.port <= 0:
            raise RuntimeError(f"invalid socks port: {proxy.port}")

    def _build_proxy_url(self, proxy: ProxyDTO) -> str:
        if proxy.username:
            auth = f"{quote(proxy.username, safe='')}:{quote(proxy.password or '', safe='')}@"
        else:
            auth = ""
        return f"{proxy.scheme}://{auth}{proxy.host}:{proxy.port}"
