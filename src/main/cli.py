import asyncio
import logging
import secrets
import sys

from dotenv import load_dotenv

from adapter.adapter_constants import START_URL
from adapter.proxy_adapter.proxy_checker import ProxyChecker
from application.dto.ea_register_data_dto import EaRegisterDataDTO
from application.dto.ea_register_result_dto import EaRegisterResultDTO
from application.dto.mailbox_dto import MailboxDTO
from application.dto.proxy_dto import ProxyDTO
from application.interfaces.i_emails_repository import IEmailsRepository
from application.interfaces.i_proxy_repository import IProxyRepository
from main.config import ROOT
from main.di import Container
from main.main_constants import REGISTER_ATTEMPTS

log = logging.getLogger("ea.register")


class Cli:
    usage = "usage: uv run python __main__.py [ID PASS]"

    def __init__(self) -> None:
        load_dotenv(ROOT / ".env")
        self.container = Container()
        settings = self.container.settings()
        settings.logs_dir.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            handlers=[
                logging.FileHandler(settings.log_path, encoding="utf-8"),
                logging.StreamHandler(sys.stdout),
            ],
        )

    def run_register(self, argv: list[str] | None = None) -> None:
        argv = argv or sys.argv
        if len(argv) not in {1, 3}:
            raise SystemExit(self.usage)
        login = argv[1] if len(argv) == 3 else None
        password = argv[2] if len(argv) == 3 else None
        asyncio.run(self._run_register(login, password))

    async def _run_register(self, login: str | None, password: str | None) -> None:
        excel = self.container.excel_repository()
        emails = self.container.emails_repository()
        emails.load_emails()
        results = excel.load_results()
        errors = excel.load_errors()
        mailboxes = await self._acquire_unused_emails(emails, results)
        proxies = self.container.proxy_repository()
        checker = self.container.proxy_checker()
        proxies.load_proxies()
        limiter = self.container.workers_limiter()
        log.info("register_start mailboxes=%s workers=%s", len(mailboxes), self.container.settings().workers)
        gathered = await asyncio.gather(
            *(
                self._register_mailbox(mailbox, proxies, checker, limiter, login, password)
                for mailbox in mailboxes
            )
        )
        proxies.save_proxies()
        emails.save_emails()
        for item in gathered:
            if item.status == "registered":
                results.append(item)
            else:
                errors.append(item)
        excel.save_workbook(emails.list_emails(), results, errors)

    async def _register_mailbox(
        self,
        mailbox: MailboxDTO,
        proxies: IProxyRepository,
        checker: ProxyChecker,
        limiter: asyncio.Semaphore,
        login: str | None,
        password: str | None,
    ) -> EaRegisterResultDTO:
        async with limiter:
            result = None
            proxy = None
            try:
                countries = self._retry_countries(proxies.list_countries())
                log.info("retry_countries email=%s %s", mailbox.email, ",".join(countries))
                for attempt in range(1, REGISTER_ATTEMPTS + 1):
                    country = countries[attempt - 1]
                    try:
                        proxy = await proxies.acquire_proxy(country)
                        await checker.check_proxy(proxy)
                        result = await self.container.register()(
                            self._build_register_data(mailbox, proxy, login, password)
                        )
                        await proxies.discard_proxy(proxy)
                        proxy = None
                        break
                    except Exception as exc:
                        if proxy is not None:
                            await proxies.release_proxy(proxy)
                            held = proxy
                            proxy = None
                        else:
                            held = None
                        if attempt >= REGISTER_ATTEMPTS:
                            result = self._error_result(
                                mailbox,
                                str(exc),
                                proxy=held,
                                country=held.country if held is not None else country,
                            )
                            break
                        log.info(
                            "register_retry email=%s attempt=%s/%s country=%s error=%s",
                            mailbox.email,
                            attempt + 1,
                            REGISTER_ATTEMPTS,
                            countries[attempt],
                            exc,
                        )
            except Exception as exc:
                result = self._error_result(mailbox, str(exc))
            finally:
                if proxy is not None:
                    await proxies.release_proxy(proxy)
            if result is None:
                return self._error_result(mailbox, "register result is empty")
            return result

    async def _acquire_unused_emails(
        self,
        emails: IEmailsRepository,
        results: list[EaRegisterResultDTO],
    ) -> list[MailboxDTO]:
        done = {item.email for item in results if item.status == "registered"}
        mailboxes: list[MailboxDTO] = []
        while True:
            try:
                mailbox = await emails.acquire_email()
            except RuntimeError:
                break
            if mailbox.email not in done:
                mailboxes.append(mailbox)
        if not mailboxes:
            raise RuntimeError("no unused emails")
        return mailboxes

    def _error_result(
        self,
        mailbox: MailboxDTO,
        error: str,
        proxy: ProxyDTO | None = None,
        country: str = "",
    ) -> EaRegisterResultDTO:
        return EaRegisterResultDTO(
            email=mailbox.email,
            email_password=mailbox.imap_password,
            origin_id="",
            password="",
            proxy=f"{proxy.host}:{proxy.port}" if proxy is not None else "",
            country=proxy.country if proxy is not None else country,
            status=error,
            error=error,
            time=EaRegisterResultDTO.current_time(),
        )

    def _retry_countries(self, countries: list[str]) -> list[str]:
        unique: list[str] = []
        seen: set[str] = set()
        for item in countries:
            code = item.strip().upper()
            if not code or code in seen:
                continue
            seen.add(code)
            unique.append(code)
        if not unique:
            raise RuntimeError("proxy country list is empty")
        pool = unique[:]
        picked: list[str] = []
        for _ in range(REGISTER_ATTEMPTS):
            if not pool:
                pool = unique[:]
            code = secrets.choice(pool)
            pool.remove(code)
            picked.append(code)
        return picked

    def _build_register_data(
        self,
        mailbox: MailboxDTO,
        proxy: ProxyDTO,
        login: str | None,
        password: str | None,
    ) -> EaRegisterDataDTO:
        return EaRegisterDataDTO(
            start_url=START_URL,
            proxy=proxy,
            mailbox=mailbox,
            login=login,
            password=password,
        )
