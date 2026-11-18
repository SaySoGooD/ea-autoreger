from __future__ import annotations

import asyncio

from adapter.emails_adapter.emails_adapter_constants import (
    DEFAULT_IMAP_PORT,
    EMAIL_SEPARATOR,
    OUTLOOK_DOMAINS,
    OUTLOOK_IMAP_HOST,
)
from application.dto.mailbox_dto import MailboxDTO
from application.interfaces.i_emails_repository import IEmailsRepository
from main.config import Settings


class InMemoryEmailsRepository(IEmailsRepository):
    def __init__(self, settings: Settings) -> None:
        self.path = settings.emails_path
        self._stored: list[MailboxDTO] = []
        self._free: asyncio.Queue[MailboxDTO] = asyncio.Queue()

    def load_emails(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("", encoding="utf-8")
        self._stored = []
        self._free = asyncio.Queue()
        for raw in self.path.read_text(encoding="utf-8").splitlines():
            line = raw.strip().lstrip("\ufeff")
            if not line:
                continue
            mailbox = self._parse_email_line(line)
            self._stored.append(mailbox)
            self._free.put_nowait(mailbox)
        if not self._stored:
            raise RuntimeError(f"email list is empty: {self.path}")

    def save_emails(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        body = "\n".join(self._format_email_line(mailbox) for mailbox in self._stored)
        if body:
            body += "\n"
        self.path.write_text(body, encoding="utf-8")

    def list_emails(self) -> list[MailboxDTO]:
        return list(self._stored)

    async def acquire_email(self) -> MailboxDTO:
        if self._free.empty():
            raise RuntimeError("no free emails")
        return await self._free.get()

    async def release_email(self, mailbox: MailboxDTO) -> None:
        await self._free.put(mailbox)

    def _parse_email_line(self, line: str) -> MailboxDTO:
        parts = [item.strip() for item in line.split(EMAIL_SEPARATOR)]
        if len(parts) != 4 or not parts[0] or "@" not in parts[0] or not parts[1] or not parts[2] or not parts[3]:
            raise RuntimeError(f"email line must be 'email|password|token|client_id': {line}")
        address, password, refresh_token, client_id = parts
        return MailboxDTO(
            email=address,
            imap_host=self._imap_host_for_email(address),
            imap_port=DEFAULT_IMAP_PORT,
            imap_user=address,
            imap_password=password,
            refresh_token=refresh_token,
            client_id=client_id,
        )

    def _format_email_line(self, mailbox: MailboxDTO) -> str:
        return EMAIL_SEPARATOR.join(
            (mailbox.email, mailbox.imap_password, mailbox.refresh_token, mailbox.client_id)
        )

    def _imap_host_for_email(self, address: str) -> str:
        domain = address.rsplit("@", 1)[-1].lower()
        if domain in OUTLOOK_DOMAINS:
            return OUTLOOK_IMAP_HOST
        return f"imap.{domain}"
