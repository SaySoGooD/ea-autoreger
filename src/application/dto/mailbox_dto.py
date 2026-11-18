from dataclasses import dataclass


@dataclass(frozen=True)
class MailboxDTO:
    email: str
    imap_host: str
    imap_port: int
    imap_user: str
    imap_password: str
    refresh_token: str = ""
    client_id: str = ""
