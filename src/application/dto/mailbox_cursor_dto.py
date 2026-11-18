from dataclasses import dataclass
from datetime import datetime

from application.dto.mailbox_dto import MailboxDTO


@dataclass(frozen=True)
class MailboxCursorDTO:
    mailbox: MailboxDTO
    seen_ids: frozenset[str]
    cutoff: datetime | None
    folder_cursors: tuple[tuple[str, int], ...]
