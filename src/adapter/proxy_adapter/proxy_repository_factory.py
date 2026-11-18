from adapter.maven_proxy_adapter.maven_proxy_adapter import MavenProxyAdapter
from adapter.proxy_adapter.inmemory_proxy_repository import InMemoryProxyRepository
from application.interfaces.i_proxy_repository import IProxyRepository
from main.config import Settings


class ProxyRepositoryFactory:
    def build_repository(self, settings: Settings) -> IProxyRepository:
        if settings.nodemaven_username and settings.nodemaven_password:
            return MavenProxyAdapter(settings)
        return InMemoryProxyRepository(settings)
