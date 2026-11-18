from abc import ABC, abstractmethod

from application.dto.mailbox_cursor_dto import MailboxCursorDTO
from application.dto.mailbox_dto import MailboxDTO


class IImapAdapter(ABC):
    @abstractmethod
    async def apply_mailbox(self, mailbox: MailboxDTO) -> MailboxCursorDTO: ...

    @abstractmethod
    async def refresh_mailbox_cursor(self, cursor: MailboxCursorDTO) -> MailboxCursorDTO: ...

    @abstractmethod
    async def wait_for_code(self, cursor: MailboxCursorDTO) -> str: ...
