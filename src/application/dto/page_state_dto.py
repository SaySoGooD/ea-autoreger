from dataclasses import dataclass


@dataclass(frozen=True)
class PageStateDTO:
    url: str
    kind: str
    execution: str
    snippet: str
