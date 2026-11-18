from dataclasses import dataclass


@dataclass(frozen=True)
class ProxyDTO:
    host: str
    port: int
    country: str
    scheme: str = "http"
    username: str | None = None
    password: str | None = None
