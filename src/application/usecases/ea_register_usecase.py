import logging

from application.dto.ea_register_data_dto import EaRegisterDataDTO
from application.dto.ea_register_result_dto import EaRegisterResultDTO
from application.dto.http_response_dto import HttpResponseDTO
from application.dto.http_session_dto import HttpSessionDTO
from application.dto.mailbox_cursor_dto import MailboxCursorDTO
from application.dto.page_state_dto import PageStateDTO
from application.interfaces.i_birth_date_generator import IBirthDateGenerator
from application.interfaces.i_ea_register_usecase import IEaRegisterUsecase
from application.interfaces.i_http_adapter import IHttpAdapter
from application.interfaces.i_imap_adapter import IImapAdapter
from application.interfaces.i_login_generator import ILoginGenerator
from application.interfaces.i_password_generator import IPasswordGenerator

log = logging.getLogger("ea.register")


class EaRegisterUsecase(IEaRegisterUsecase):
    def __init__(
        self,
        http: IHttpAdapter,
        imap: IImapAdapter,
        logins: ILoginGenerator,
        passwords: IPasswordGenerator,
        births: IBirthDateGenerator,
    ) -> None:
        self.http = http
        self.imap = imap
        self.logins = logins
        self.passwords = passwords
        self.births = births

    async def __call__(self, data: EaRegisterDataDTO) -> EaRegisterResultDTO:
        log.info("start email=%s country=%s", data.mailbox.email, data.proxy.country)
        session = await self.http.open_http_session(data.proxy)
        try:
            cursor = await self.imap.apply_mailbox(data.mailbox)
            session, page = await self._open_page(session, data.start_url)
            session, page = await self._submit_dob(session, page, data)
            cursor = await self.imap.refresh_mailbox_cursor(cursor)
            session, page = await self._submit_email(session, page, data)
            session, page = await self._submit_code(session, page, cursor)
            session, origin_id, password = await self._submit_origin(session, page, data)
            log.info("registered origin_id=%s password=%s", origin_id, password)
            return EaRegisterResultDTO(
                email=data.mailbox.email,
                email_password=data.mailbox.imap_password,
                origin_id=origin_id,
                password=password,
                proxy=f"{data.proxy.host}:{data.proxy.port}",
                country=data.proxy.country,
                status="registered",
                error="",
                time=EaRegisterResultDTO.current_time(),
            )
        finally:
            await self.http.save_session(session, data.mailbox.email)

    async def _submit_dob(
        self,
        session: HttpSessionDTO,
        page: PageStateDTO,
        data: EaRegisterDataDTO,
    ) -> tuple[HttpSessionDTO, PageStateDTO]:
        birth = self.births.generate_birth_date()
        await self._expect_kind(session, page, "dob")
        session, _ = await self.http.send_ajax(
            session,
            "/p/ajax/user/checkUnderage",
            page.url,
            params={"requestorId": "portal", "age": birth.age, "country": data.proxy.country},
        )
        session, page = await self._submit_form(
            session,
            page,
            {
                "verification": "",
                "cid": "",
                "underage": "false",
                "passkeySupportStatus": "supported",
                "_eventId": "submit",
                "country": data.proxy.country,
                "dobMonth": birth.month,
                "dobDay": birth.day,
                "dobYear": birth.year,
                "koreaVerifyType": "iPin",
            },
        )
        await self._expect_kind(session, page, "email")
        return session, page

    async def _submit_email(
        self,
        session: HttpSessionDTO,
        page: PageStateDTO,
        data: EaRegisterDataDTO,
    ) -> tuple[HttpSessionDTO, PageStateDTO]:
        session, _ = await self.http.send_ajax(
            session,
            "/p/ajax/user/checkEmailExisted",
            page.url,
            params={"requestorId": "portal", "email": data.mailbox.email},
        )
        session, page = await self._submit_form(
            session,
            page,
            {
                "verification": "",
                "cid": "",
                "_eventId": "submit",
                "email": data.mailbox.email,
                "parentEmail": "",
                "_readAcceptUnderage": "on",
                "_contactMe": "on",
                "_readAccept": "on",
            },
        )
        await self._expect_kind(session, page, "verify")
        return session, page

    async def _submit_code(
        self,
        session: HttpSessionDTO,
        page: PageStateDTO,
        cursor: MailboxCursorDTO,
    ) -> tuple[HttpSessionDTO, PageStateDTO]:
        await self.http.save_session(session, cursor.mailbox.email)
        code = await self.imap.wait_for_code(cursor)
        log.info("submit_code")
        session, page = await self._submit_form(
            session,
            page,
            {"verification": "", "emailVerifyCode": code, "_eventId": "submit"},
        )
        await self._expect_kind(session, page, "origin")
        return session, page

    async def _submit_origin(
        self,
        session: HttpSessionDTO,
        page: PageStateDTO,
        data: EaRegisterDataDTO,
    ) -> tuple[HttpSessionDTO, str, str]:
        session, origin_id = await self._take_origin(session, page, data.login)
        password = data.password or self.passwords.generate_password(origin_id, data.mailbox.email.split("@")[0])
        log.info("submit_origin origin_id=%s", origin_id)
        session, password_check = await self.http.send_ajax(
            session,
            "/p/ajax/user/checkPassword",
            page.url,
            data={"requestorId": "portal", "password": password},
        )
        if password_check.get("status") is not True:
            log.error("password_rejected message=%s", password_check.get("message"))
            raise RuntimeError(password_check.get("message") or "password_rejected")
        session, page = await self._submit_form(
            session,
            page,
            {
                "verification": "",
                "cid": "",
                "_eventId": "submit",
                "originId": origin_id,
                "password": password,
                "_readAcceptUnderage": "on",
                "_readAccept": "on",
                "readAccept": "on",
                "thirdPartyCaptchaResponse": "",
            },
        )
        await self._expect_kind(session, page, "done")
        return session, origin_id, password

    async def _take_origin(
        self,
        session: HttpSessionDTO,
        page: PageStateDTO,
        origin_id: str | None,
    ) -> tuple[HttpSessionDTO, str]:
        check = {"message": "origin_rejected"}
        for _ in range(8):
            candidate = origin_id or self.logins.generate_login()
            session, check = await self.http.send_ajax(
                session,
                "/p/ajax/user/checkOriginId",
                page.url,
                params={"requestorId": "portal", "originId": candidate},
            )
            if check.get("status") is True:
                return session, candidate
            log.info("origin_taken origin_id=%s message=%s", candidate, check.get("message"))
            if origin_id:
                break
        raise RuntimeError(check.get("message") or "origin_rejected")

    async def _open_page(self, session: HttpSessionDTO, url: str) -> tuple[HttpSessionDTO, PageStateDTO]:
        session, resp = await self.http.send_get(session, url)
        return session, self._apply_response(resp)

    async def _submit_form(
        self,
        session: HttpSessionDTO,
        page: PageStateDTO,
        data: dict,
    ) -> tuple[HttpSessionDTO, PageStateDTO]:
        session, resp = await self.http.send_post(
            session,
            page.url,
            data=data,
            headers={
                "content-type": "application/x-www-form-urlencoded",
                "origin": "https://signin.ea.com",
                "referer": page.url,
                "upgrade-insecure-requests": "1",
            },
        )
        return session, self._apply_response(resp)

    def _apply_response(self, resp: HttpResponseDTO) -> PageStateDTO:
        page = PageStateDTO(
            resp.url,
            self._page_kind(resp.url, resp.text),
            self.http.parse_query_param(resp.url, "execution"),
            self.http.extract_html_snippet(resp.text),
        )
        log.info("page kind=%s execution=%s", page.kind, page.execution)
        return page

    async def _expect_kind(self, session: HttpSessionDTO, page: PageStateDTO, kind: str) -> PageStateDTO:
        if page.kind == kind:
            return page
        log.error("unexpected_page expected=%s got=%s snippet=%s", kind, page.kind, page.snippet)
        raise RuntimeError(f"expected {kind}, got {page.kind}")

    def _page_kind(self, url: str, html: str) -> str:
        if "access_token=" in url:
            return "done"
        low = html.lower()
        if 'name="emailverifycode"' in low or "email verification" in low or "verify your email" in low or "we sent a code" in low:
            return "verify"
        if 'name="originid"' in low:
            return "origin"
        if 'name="email"' in low:
            return "email"
        if 'name="country"' in low:
            return "dob"
        if "technical difficulties" in low:
            return "error"
        return "unknown"
