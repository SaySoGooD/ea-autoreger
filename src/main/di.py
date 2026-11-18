import asyncio

from dependency_injector import containers, providers

from adapter.emails_adapter.inmemory_emails_repository import InMemoryEmailsRepository
from adapter.excel_adapter.pandas_excel_repository import PandasExcelRepository
from adapter.httpx_http_adapter import HttpxHttpAdapter
from adapter.outlook_imap_adapter.outlook_imap_adapter import OutlookImapAdapter
from adapter.proxy_adapter.proxy_checker import ProxyChecker
from adapter.proxy_adapter.proxy_repository_factory import ProxyRepositoryFactory
from adapter.variable_generators.random_birth_date_generator import RandomBirthDateGenerator
from adapter.variable_generators.random_login_generator import RandomLoginGenerator
from adapter.variable_generators.random_password_generator import RandomPasswordGenerator
from adapter.variable_generators.random_useragent_generator import RandomUserAgentGenerator
from application.usecases.ea_register_usecase import EaRegisterUsecase
from main.config import Settings


class Container(containers.DeclarativeContainer):
    settings = providers.Singleton(Settings)
    login_generator = providers.Singleton(RandomLoginGenerator)
    password_generator = providers.Singleton(RandomPasswordGenerator)
    useragent_generator = providers.Singleton(RandomUserAgentGenerator)
    birth_date_generator = providers.Singleton(RandomBirthDateGenerator)
    http_adapter = providers.Singleton(
        HttpxHttpAdapter,
        settings=settings,
        useragent_generator=useragent_generator,
    )
    imap_adapter = providers.Singleton(OutlookImapAdapter, settings=settings)
    proxy_repository = providers.Singleton(ProxyRepositoryFactory().build_repository, settings=settings)
    proxy_checker = providers.Singleton(ProxyChecker, settings=settings)
    emails_repository = providers.Singleton(InMemoryEmailsRepository, settings=settings)
    excel_repository = providers.Singleton(PandasExcelRepository, settings=settings)
    workers_limiter = providers.Singleton(asyncio.Semaphore, settings.provided.workers)
    register = providers.Singleton(
        EaRegisterUsecase,
        http=http_adapter,
        imap=imap_adapter,
        logins=login_generator,
        passwords=password_generator,
        births=birth_date_generator,
    )
