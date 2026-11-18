from abc import ABC, abstractmethod

from application.dto.http_response_dto import HttpResponseDTO
from application.dto.http_session_dto import HttpSessionDTO
from application.dto.proxy_dto import ProxyDTO


class IHttpAdapter(ABC):
    @abstractmethod
    async def open_http_session(self, proxy: ProxyDTO) -> HttpSessionDTO: ...

    @abstractmethod
    async def send_get(
        self,
        session: HttpSessionDTO,
        url: str,
        params: dict | None = None,
        headers: dict | None = None,
    ) -> tuple[HttpSessionDTO, HttpResponseDTO]: ...

    @abstractmethod
    async def send_post(
        self,
        session: HttpSessionDTO,
        url: str,
        data: dict | None = None,
        headers: dict | None = None,
    ) -> tuple[HttpSessionDTO, HttpResponseDTO]: ...

    @abstractmethod
    async def send_ajax(
        self,
        session: HttpSessionDTO,
        path: str,
        referer: str,
        params: dict | None = None,
        data: dict | None = None,
    ) -> tuple[HttpSessionDTO, dict]: ...

    @abstractmethod
    async def save_session(self, session: HttpSessionDTO, name: str) -> None: ...

    @abstractmethod
    async def load_session(self, session: HttpSessionDTO, name: str) -> tuple[HttpSessionDTO, HttpResponseDTO]: ...

    @abstractmethod
    def parse_query_param(self, url: str, name: str) -> str: ...

    @abstractmethod
    def extract_html_snippet(self, html: str) -> str: ...
