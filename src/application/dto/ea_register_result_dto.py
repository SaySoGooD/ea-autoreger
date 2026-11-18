from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class EaRegisterResultDTO:
    email: str
    email_password: str
    origin_id: str
    password: str
    proxy: str
    country: str
    status: str
    error: str
    time: str

    @staticmethod
    def current_time() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
