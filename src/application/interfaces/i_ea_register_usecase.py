from abc import ABC, abstractmethod

from application.dto.ea_register_data_dto import EaRegisterDataDTO
from application.dto.ea_register_result_dto import EaRegisterResultDTO


class IEaRegisterUsecase(ABC):
    @abstractmethod
    async def __call__(self, data: EaRegisterDataDTO) -> EaRegisterResultDTO: ...
