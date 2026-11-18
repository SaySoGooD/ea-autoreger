from abc import ABC, abstractmethod

from application.dto.birth_date_dto import BirthDateDTO


class IBirthDateGenerator(ABC):
    @abstractmethod
    def generate_birth_date(self) -> BirthDateDTO: ...
