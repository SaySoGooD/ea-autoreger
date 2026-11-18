from __future__ import annotations

import asyncio
import email
import imaplib
import logging
import time
from email.header import decode_header
from email.message import Message

from adapter.mail_adapter.mail_adapter_constants import CODE_RE, FALLBACK_RE, FOLDERS, IMAP_SOCKET_TIMEOUT
from application.dto.mailbox_cursor_dto import MailboxCursorDTO
from application.dto.mailbox_dto import MailboxDTO
from application.interfaces.i_imap_adapter import IImapAdapter
from main.config import Settings

log = logging.getLogger("ea.register")


class ImapAdapter(IImapAdapter):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def apply_mailbox(self, mailbox: MailboxDTO) -> MailboxCursorDTO:
        cursor = await self._capture_mailbox_cursor(mailbox)
        log.info("mailbox_applied email=%s host=%s", mailbox.email, mailbox.imap_host)
        return cursor

    async def refresh_mailbox_cursor(self, cursor: MailboxCursorDTO) -> MailboxCursorDTO:
        return await self._capture_mailbox_cursor(cursor.mailbox)

    async def wait_for_code(self, cursor: MailboxCursorDTO) -> str:
        if not cursor.mailbox.imap_password:
            raise RuntimeError("imap mailbox is empty")
        if not cursor.folder_cursors:
            raise RuntimeError("imap mailbox cursor is empty")
        deadline = time.monotonic() + self.settings.imap_timeout
        while True:
            code = await asyncio.to_thread(self._latest_mail_code, cursor)
            if code:
                log.info("imap_code_received code=%s", code)
                return code
            if time.monotonic() >= deadline:
                raise TimeoutError("email code not found")
            log.info("imap_wait remaining=%.0fs", deadline - time.monotonic())
            await asyncio.sleep(self.settings.imap_poll)

    async def _capture_mailbox_cursor(self, mailbox: MailboxDTO) -> MailboxCursorDTO:
        cursors = await asyncio.to_thread(self._snapshot_folder_cursors, mailbox)
        return MailboxCursorDTO(
            mailbox=mailbox,
            seen_ids=frozenset(),
            cutoff=None,
            folder_cursors=tuple(cursors.items()),
        )

    def _snapshot_folder_cursors(self, mailbox: MailboxDTO) -> dict[str, int]:
        client = self._open_imap_session(mailbox)
        try:
            cursors = {}
            for folder in FOLDERS:
                if not self._select_folder(client, folder):
                    continue
                cursors[folder] = self._read_uidnext(client)
            if "INBOX" not in cursors:
                raise RuntimeError("imap inbox is unavailable")
            return cursors
        finally:
            self._close_imap_session(client)

    def _latest_mail_code(self, cursor: MailboxCursorDTO) -> str | None:
        client = self._open_imap_session(cursor.mailbox)
        try:
            for folder, after_uid in cursor.folder_cursors:
                if not self._select_folder(client, folder):
                    continue
                code = self._scan_new_messages(client, after_uid)
                if code:
                    return code
            return None
        finally:
            self._close_imap_session(client)

    def _open_imap_session(self, mailbox: MailboxDTO) -> imaplib.IMAP4_SSL:
        client = imaplib.IMAP4_SSL(mailbox.imap_host, mailbox.imap_port, timeout=IMAP_SOCKET_TIMEOUT)
        client.login(mailbox.imap_user, mailbox.imap_password)
        return client

    def _close_imap_session(self, client: imaplib.IMAP4_SSL) -> None:
        try:
            client.logout()
        except Exception:
            pass

    def _select_folder(self, client: imaplib.IMAP4_SSL, folder: str) -> bool:
        status, _ = client.select(folder, readonly=True)
        if status == "OK":
            return True
        log.debug("imap_skip_folder folder=%s", folder)
        return False

    def _read_uidnext(self, client: imaplib.IMAP4_SSL) -> int:
        raw = client.untagged_responses.get("UIDNEXT", [b"1"])[0]
        if isinstance(raw, bytes):
            raw = raw.decode()
        return int(raw)

    def _scan_new_messages(self, client: imaplib.IMAP4_SSL, after_uid: int) -> str | None:
        status, data = client.uid("SEARCH", None, f"{after_uid}:*")
        if status != "OK" or not data or not data[0]:
            return None
        uids = [item for item in data[0].split() if int(item) >= after_uid]
        for msg_id in reversed(uids):
            status, fetched = client.uid("FETCH", msg_id, "(RFC822)")
            if status != "OK" or not fetched or not fetched[0]:
                continue
            raw = fetched[0][1]
            if not isinstance(raw, (bytes, bytearray)):
                continue
            message = email.message_from_bytes(raw)
            if not self._from_ea(message):
                continue
            code = self._extract_code(message)
            if code:
                return code
        return None

    def _from_ea(self, message: Message) -> bool:
        sender = self._header_value(message, "From").lower()
        return "ea.com" in sender or "electronic arts" in sender

    def _extract_code(self, message: Message) -> str | None:
        body = self._message_text(message)
        match = CODE_RE.search(body)
        if match:
            return match.group(1)
        codes = FALLBACK_RE.findall(body)
        return codes[0] if len(codes) == 1 else None

    def _message_text(self, message: Message) -> str:
        parts = []
        if message.is_multipart():
            for part in message.walk():
                if part.get_content_type() not in {"text/plain", "text/html"}:
                    continue
                payload = part.get_payload(decode=True)
                if not payload:
                    continue
                charset = part.get_content_charset() or "utf-8"
                parts.append(payload.decode(charset, errors="replace"))
        else:
            payload = message.get_payload(decode=True)
            if payload:
                charset = message.get_content_charset() or "utf-8"
                parts.append(payload.decode(charset, errors="replace"))
        return "\n".join(parts)

    def _header_value(self, message: Message, name: str) -> str:
        raw = message.get(name, "")
        chunks = []
        for piece, encoding in decode_header(raw):
            if isinstance(piece, bytes):
                chunks.append(piece.decode(encoding or "utf-8", errors="replace"))
            else:
                chunks.append(piece)
        return " ".join(chunks)
