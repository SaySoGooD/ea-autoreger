from __future__ import annotations

import secrets
import string

from adapter.maven_proxy_adapter.maven_proxy_adapter_constants import (
    MAVEN_EUROPE_COUNTRIES,
    MAVEN_FILTER,
    MAVEN_HOST,
    MAVEN_HTTP_PORT,
    MAVEN_SID_LENGTH,
    MAVEN_SOCKS_PORT,
)
from adapter.proxy_adapter.proxy_adapter_constants import PROXY_SCHEMES, SOCKS_SCHEMES
from application.dto.proxy_dto import ProxyDTO
from application.interfaces.i_proxy_repository import IProxyRepository
from main.config import Settings


class MavenProxyAdapter(IProxyRepository):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def load_proxies(self) -> None:
        if not self.settings.nodemaven_username or not self.settings.nodemaven_password:
            raise RuntimeError("nodemaven username or password is empty")
        if not self._country_codes():
            raise RuntimeError("nodemaven country is empty")
        if self.settings.nodemaven_scheme not in PROXY_SCHEMES:
            raise RuntimeError(f"unsupported nodemaven scheme: {self.settings.nodemaven_scheme}")

    def save_proxies(self) -> None:
        return

    def list_countries(self) -> list[str]:
        return [item.upper() for item in self._country_codes()]

    async def acquire_proxy(self, country: str) -> ProxyDTO:
        chosen = country.strip().lower()
        if chosen not in self._country_codes():
            raise RuntimeError(f"unsupported nodemaven country: {country}")
        scheme = self.settings.nodemaven_scheme
        return ProxyDTO(
            host=MAVEN_HOST,
            port=MAVEN_SOCKS_PORT if scheme in SOCKS_SCHEMES else MAVEN_HTTP_PORT,
            country=chosen.upper(),
            scheme=scheme,
            username=self._build_username(chosen),
            password=self.settings.nodemaven_password,
        )

    async def release_proxy(self, proxy: ProxyDTO) -> None:
        return

    async def discard_proxy(self, proxy: ProxyDTO) -> None:
        return

    def _country_codes(self) -> list[str]:
        raw = [item.strip().lower() for item in self.settings.nodemaven_country.split(",") if item.strip()]
        return raw or list(MAVEN_EUROPE_COUNTRIES)

    def _build_username(self, country: str) -> str:
        parts = [self.settings.nodemaven_username, f"country-{country.lower()}"]
        if self.settings.nodemaven_type.lower() == "mobile":
            parts.append("type-mobile")
        parts.append(f"sid-{self._session_id()}")
        parts.append(f"filter-{MAVEN_FILTER}")
        return "-".join(parts)

    def _session_id(self) -> str:
        alphabet = string.ascii_lowercase + string.digits
        return "".join(secrets.choice(alphabet) for _ in range(MAVEN_SID_LENGTH))
