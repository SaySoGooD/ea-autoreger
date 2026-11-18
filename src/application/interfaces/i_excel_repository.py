from abc import ABC, abstractmethod

from application.dto.ea_register_result_dto import EaRegisterResultDTO
from application.dto.mailbox_dto import MailboxDTO


class IExcelRepository(ABC):
    @abstractmethod
    def load_results(self) -> list[EaRegisterResultDTO]: ...

    @abstractmethod
    def load_errors(self) -> list[EaRegisterResultDTO]: ...

    @abstractmethod
    def save_workbook(
        self,
        inputs: list[MailboxDTO],
        results: list[EaRegisterResultDTO],
        errors: list[EaRegisterResultDTO],
    ) -> None: ...
