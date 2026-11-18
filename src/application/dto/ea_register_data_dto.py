from dataclasses import dataclass

from application.dto.mailbox_dto import MailboxDTO
from application.dto.proxy_dto import ProxyDTO


@dataclass(frozen=True)
class EaRegisterDataDTO:
    start_url: str
    proxy: ProxyDTO
    mailbox: MailboxDTO
    login: str | None = None
    password: str | None = None
