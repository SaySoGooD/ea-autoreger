from dataclasses import dataclass


@dataclass(frozen=True)
class BirthDateDTO:
    day: str
    month: str
    year: str
    age: str
