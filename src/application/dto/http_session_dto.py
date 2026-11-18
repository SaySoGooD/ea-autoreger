from dataclasses import dataclass

from application.dto.proxy_dto import ProxyDTO


@dataclass(frozen=True)
class HttpCookieDTO:
    name: str
    value: str
    domain: str
    path: str


@dataclass(frozen=True)
class HttpSessionDTO:
    proxy: ProxyDTO
    user_agent: str
    cookies: tuple[HttpCookieDTO, ...]
    url: str
