from abc import ABC, abstractmethod

from application.dto.mailbox_dto import MailboxDTO


class IEmailsRepository(ABC):
    @abstractmethod
    def load_emails(self) -> None: ...

    @abstractmethod
    def save_emails(self) -> None: ...

    @abstractmethod
    def list_emails(self) -> list[MailboxDTO]: ...

    @abstractmethod
    async def acquire_email(self) -> MailboxDTO: ...

    @abstractmethod
    async def release_email(self, mailbox: MailboxDTO) -> None: ...
