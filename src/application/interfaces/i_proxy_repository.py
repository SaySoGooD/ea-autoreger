from abc import ABC, abstractmethod

from application.dto.proxy_dto import ProxyDTO


class IProxyRepository(ABC):
    @abstractmethod
    def load_proxies(self) -> None: ...

    @abstractmethod
    def save_proxies(self) -> None: ...

    @abstractmethod
    def list_countries(self) -> list[str]: ...

    @abstractmethod
    async def acquire_proxy(self, country: str) -> ProxyDTO: ...

    @abstractmethod
    async def release_proxy(self, proxy: ProxyDTO) -> None: ...

    @abstractmethod
    async def discard_proxy(self, proxy: ProxyDTO) -> None: ...
