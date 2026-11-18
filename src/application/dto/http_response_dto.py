from dataclasses import dataclass


@dataclass(frozen=True)
class HttpResponseDTO:
    url: str
    status: int
    text: str
