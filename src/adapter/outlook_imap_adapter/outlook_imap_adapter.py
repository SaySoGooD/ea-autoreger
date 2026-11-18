from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone

import httpx

from adapter.outlook_imap_adapter.outlook_imap_adapter_constants import (
    CODE_RE,
    FALLBACK_RE,
    GRAPH_CUTOFF_SKEW_SECONDS,
    GRAPH_FOLDERS,
    GRAPH_LIST_FIELDS,
    GRAPH_PAGE_SIZE,
    GRAPH_SNAPSHOT_FIELDS,
    MICROSOFT_GRAPH_SCOPE,
    MICROSOFT_GRAPH_URL,
    MICROSOFT_TOKEN_URL,
)
from application.dto.mailbox_cursor_dto import MailboxCursorDTO
from application.dto.mailbox_dto import MailboxDTO
from application.interfaces.i_imap_adapter import IImapAdapter
from main.config import Settings

log = logging.getLogger("ea.register")


class OutlookImapAdapter(IImapAdapter):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def apply_mailbox(self, mailbox: MailboxDTO) -> MailboxCursorDTO:
        if not mailbox.refresh_token or not mailbox.client_id:
            raise RuntimeError("outlook mailbox token is empty")
        cursor = await self._capture_mailbox_cursor(mailbox)
        log.info("mailbox_applied email=%s host=graph", mailbox.email)
        return cursor

    async def refresh_mailbox_cursor(self, cursor: MailboxCursorDTO) -> MailboxCursorDTO:
        return await self._capture_mailbox_cursor(cursor.mailbox)

    async def wait_for_code(self, cursor: MailboxCursorDTO) -> str:
        if cursor.cutoff is None:
            raise RuntimeError("outlook mailbox cursor is empty")
        seen_ids = set(cursor.seen_ids)
        deadline = time.monotonic() + self.settings.imap_timeout
        async with httpx.AsyncClient(timeout=self.settings.imap_timeout, trust_env=False) as http:
            while True:
                try:
                    code = await self._latest_mail_code(http, cursor.mailbox, seen_ids, cursor.cutoff)
                except Exception as exc:
                    log.info("imap_wait error=%s remaining=%.0fs", exc, max(0, deadline - time.monotonic()))
                    code = None
                if code:
                    log.info("imap_code_received code=%s", code)
                    return code
                if time.monotonic() >= deadline:
                    raise TimeoutError("email code not found")
                log.info("imap_wait remaining=%.0fs", deadline - time.monotonic())
                await asyncio.sleep(self.settings.imap_poll)

    async def _capture_mailbox_cursor(self, mailbox: MailboxDTO) -> MailboxCursorDTO:
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=GRAPH_CUTOFF_SKEW_SECONDS)
        async with httpx.AsyncClient(timeout=self.settings.imap_timeout, trust_env=False) as http:
            seen_ids = await self._snapshot_message_ids(http, mailbox)
        return MailboxCursorDTO(
            mailbox=mailbox,
            seen_ids=frozenset(seen_ids),
            cutoff=cutoff,
            folder_cursors=(),
        )

    async def _snapshot_message_ids(self, http: httpx.AsyncClient, mailbox: MailboxDTO) -> set[str]:
        token = await self._fetch_access_token(http, mailbox)
        ids: set[str] = set()
        for folder in GRAPH_FOLDERS:
            for item in await self._fetch_graph_messages(
                http, token, folder, GRAPH_SNAPSHOT_FIELDS, required=folder == "inbox"
            ):
                message_id = item.get("id")
                if message_id:
                    ids.add(message_id)
        return ids

    async def _latest_mail_code(
        self,
        http: httpx.AsyncClient,
        mailbox: MailboxDTO,
        seen_ids: set[str],
        cutoff: datetime,
    ) -> str | None:
        token = await self._fetch_access_token(http, mailbox)
        for folder in GRAPH_FOLDERS:
            for item in await self._fetch_graph_messages(http, token, folder, GRAPH_LIST_FIELDS):
                message_id = item.get("id")
                if not message_id or message_id in seen_ids:
                    continue
                received_at = self._message_received_at(item)
                if received_at is None or received_at < cutoff:
                    if self._from_ea(item) and received_at is not None:
                        log.info("imap_skip_old_mail id=%s received=%s", message_id, received_at)
                        seen_ids.add(message_id)
                    continue
                if not self._from_ea(item):
                    continue
                code = self._extract_code(await self._fetch_graph_message_text(http, token, message_id, item))
                if code:
                    seen_ids.add(message_id)
                    return code
        return None

    async def _fetch_graph_messages(
        self,
        http: httpx.AsyncClient,
        token: str,
        folder: str,
        fields: str,
        *,
        required: bool = False,
    ) -> list[dict]:
        response = await http.get(
            f"{MICROSOFT_GRAPH_URL}/me/mailFolders/{folder}/messages",
            params={
                "$top": GRAPH_PAGE_SIZE,
                "$orderby": "receivedDateTime desc",
                "$select": fields,
            },
            headers={"authorization": f"Bearer {token}"},
        )
        if response.status_code != 200:
            if required:
                raise RuntimeError(f"graph folder {folder} status={response.status_code}")
            log.debug("graph_skip_folder folder=%s status=%s", folder, response.status_code)
            return []
        payload = response.json()
        items = payload.get("value")
        return items if isinstance(items, list) else []

    async def _fetch_access_token(self, http: httpx.AsyncClient, mailbox: MailboxDTO) -> str:
        response = await http.post(
            MICROSOFT_TOKEN_URL,
            data={
                "client_id": mailbox.client_id,
                "grant_type": "refresh_token",
                "refresh_token": mailbox.refresh_token,
                "scope": MICROSOFT_GRAPH_SCOPE,
            },
        )
        try:
            payload = response.json()
        except Exception as exc:
            raise RuntimeError("oauth token response is invalid") from exc
        token = payload.get("access_token")
        if not token:
            raise RuntimeError(payload.get("error_description") or payload.get("error") or "oauth token rejected")
        return token

    def _from_ea(self, item: dict) -> bool:
        sender = (((item.get("from") or {}).get("emailAddress") or {}).get("address") or "").lower()
        name = (((item.get("from") or {}).get("emailAddress") or {}).get("name") or "").lower()
        return "ea.com" in sender or "electronic arts" in sender or "electronic arts" in name

    def _message_received_at(self, item: dict) -> datetime | None:
        raw = item.get("receivedDateTime")
        if not isinstance(raw, str) or not raw:
            return None
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None

    async def _fetch_graph_message_text(
        self,
        http: httpx.AsyncClient,
        token: str,
        message_id: str,
        item: dict,
    ) -> str:
        response = await http.get(
            f"{MICROSOFT_GRAPH_URL}/me/messages/{message_id}",
            params={"$select": "subject,body"},
            headers={"authorization": f"Bearer {token}"},
        )
        if response.status_code != 200:
            return item.get("subject") or ""
        payload = response.json()
        body = payload.get("body") or {}
        return f"{payload.get('subject') or item.get('subject') or ''}\n{body.get('content') or ''}"

    def _extract_code(self, body: str) -> str | None:
        match = CODE_RE.search(body)
        if match:
            return match.group(1)
        codes = FALLBACK_RE.findall(body)
        return codes[0] if len(codes) == 1 else None
