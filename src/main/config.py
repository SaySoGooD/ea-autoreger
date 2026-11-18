from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="EA_",
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    timeout: float
    imap_timeout: float
    imap_poll: float
    workers: int = Field(default=3, ge=1)
    nodemaven_username: str = ""
    nodemaven_password: str = ""
    nodemaven_country: str = ""
    nodemaven_scheme: str = "socks5"
    nodemaven_type: str = "residential"

    @property
    def logs_dir(self) -> Path:
        return ROOT / "logs"

    @property
    def sessions_dir(self) -> Path:
        return ROOT / "data" / "sessions"

    @property
    def jsonl_path(self) -> Path:
        return self.logs_dir / "http_register.jsonl"

    @property
    def log_path(self) -> Path:
        return self.logs_dir / "http_register.log"

    @property
    def proxies_path(self) -> Path:
        return ROOT / "data" / "proxies.txt"

    @property
    def emails_path(self) -> Path:
        return ROOT / "data" / "emails.txt"

    @property
    def results_xlsx_path(self) -> Path:
        return ROOT / "data" / "result_emails.xlsx"
