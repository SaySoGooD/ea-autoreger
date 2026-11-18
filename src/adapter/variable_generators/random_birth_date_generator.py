from datetime import date, timedelta

import secrets

from adapter.variable_generators.variable_data_constants import BIRTH_AGE_MAX, BIRTH_AGE_MIN
from application.dto.birth_date_dto import BirthDateDTO
from application.interfaces.i_birth_date_generator import IBirthDateGenerator


class RandomBirthDateGenerator(IBirthDateGenerator):
    def generate_birth_date(self) -> BirthDateDTO:
        today = date.today()
        latest = self._shift_years(today, BIRTH_AGE_MIN)
        earliest = self._shift_years(today, BIRTH_AGE_MAX)
        birth = earliest + timedelta(days=secrets.randbelow((latest - earliest).days + 1))
        age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
        return BirthDateDTO(day=str(birth.day), month=str(birth.month), year=str(birth.year), age=str(age))

    def _shift_years(self, stamp: date, years: int) -> date:
        try:
            return stamp.replace(year=stamp.year - years)
        except ValueError:
            return stamp.replace(year=stamp.year - years, day=28)
