from __future__ import annotations

import pandas
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from adapter.excel_adapter.excel_adapter_constants import (
    COLUMN_WIDTH_MAX,
    COLUMN_WIDTH_MIN,
    COLUMN_WIDTH_PADDING,
    ERRORS_SHEET,
    INPUT_COLUMNS,
    INPUT_SHEET,
    RESULT_COLUMNS,
    RESULTS_SHEET,
    ROW_HEIGHT_MAX,
    ROW_HEIGHT_MIN,
    ROW_HEIGHT_PER_LINE,
)
from application.dto.ea_register_result_dto import EaRegisterResultDTO
from application.dto.mailbox_dto import MailboxDTO
from application.interfaces.i_excel_repository import IExcelRepository
from main.config import Settings


class PandasExcelRepository(IExcelRepository):
    def __init__(self, settings: Settings) -> None:
        self.output_path = settings.results_xlsx_path

    def load_results(self) -> list[EaRegisterResultDTO]:
        rows = self._load_result_sheet(RESULTS_SHEET)
        if ERRORS_SHEET not in self._sheet_names():
            return [item for item in rows if item.status == "registered"]
        return rows

    def load_errors(self) -> list[EaRegisterResultDTO]:
        names = self._sheet_names()
        if ERRORS_SHEET in names:
            return self._load_result_sheet(ERRORS_SHEET)
        return [item for item in self._load_result_sheet(RESULTS_SHEET) if item.status != "registered"]

    def save_workbook(
        self,
        inputs: list[MailboxDTO],
        results: list[EaRegisterResultDTO],
        errors: list[EaRegisterResultDTO],
    ) -> None:
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        input_payload = [
            {
                "email": item.email,
                "password": item.imap_password,
                "token": item.refresh_token,
                "client_id": item.client_id,
            }
            for item in inputs
        ]
        with pandas.ExcelWriter(self.output_path, engine="openpyxl") as writer:
            pandas.DataFrame(input_payload, columns=list(INPUT_COLUMNS)).to_excel(
                writer, sheet_name=INPUT_SHEET, index=False
            )
            pandas.DataFrame(self._result_payload(results), columns=list(RESULT_COLUMNS)).to_excel(
                writer, sheet_name=RESULTS_SHEET, index=False
            )
            pandas.DataFrame(self._result_payload(errors), columns=list(RESULT_COLUMNS)).to_excel(
                writer, sheet_name=ERRORS_SHEET, index=False
            )
            for worksheet in writer.book.worksheets:
                self._fit_sheet(worksheet)

    def _sheet_names(self) -> set[str]:
        if not self.output_path.exists():
            return set()
        return set(pandas.ExcelFile(self.output_path).sheet_names)

    def _load_result_sheet(self, sheet: str) -> list[EaRegisterResultDTO]:
        if sheet not in self._sheet_names():
            return []
        frame = pandas.read_excel(self.output_path, sheet_name=sheet, dtype=str)
        for column in RESULT_COLUMNS:
            if column not in frame.columns:
                frame[column] = ""
        passwords = self._input_passwords()
        results = []
        for row in frame.to_dict(orient="records"):
            email = self._cell_text(row.get("email address")) or self._cell_text(row.get("email"))
            if not email:
                continue
            email_password = self._cell_text(row.get("email password")) or passwords.get(email, "")
            results.append(
                EaRegisterResultDTO(
                    email=email,
                    email_password=email_password,
                    origin_id=self._cell_text(row.get("origin id")) or self._cell_text(row.get("origin_id")),
                    password=self._cell_text(row.get("ea password")) or self._cell_text(row.get("password")),
                    proxy=self._cell_text(row.get("proxy")),
                    country=self._cell_text(row.get("country")),
                    status=self._cell_text(row.get("status")),
                    error=self._cell_text(row.get("error")),
                    time=self._cell_text(row.get("time")),
                )
            )
        return results

    def _input_passwords(self) -> dict[str, str]:
        if INPUT_SHEET not in self._sheet_names():
            return {}
        frame = pandas.read_excel(self.output_path, sheet_name=INPUT_SHEET, dtype=str)
        passwords: dict[str, str] = {}
        for row in frame.to_dict(orient="records"):
            email = self._cell_text(row.get("email"))
            password = self._cell_text(row.get("password"))
            if email and password:
                passwords[email] = password
        return passwords

    def _result_payload(self, rows: list[EaRegisterResultDTO]) -> list[dict]:
        return [
            {
                "email address": item.email,
                "ea password": item.password,
                "email password": item.email_password,
                "origin id": item.origin_id,
                "proxy": item.proxy,
                "country": item.country,
                "status": item.status,
                "error": item.error,
                "time": item.time,
            }
            for item in rows
        ]

    def _fit_sheet(self, worksheet: Worksheet) -> None:
        alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        for column_cells in worksheet.columns:
            letter = get_column_letter(column_cells[0].column)
            widest = 0
            for cell in column_cells:
                cell.alignment = alignment
                text = "" if cell.value is None else str(cell.value)
                for line in text.splitlines() or [""]:
                    widest = max(widest, len(line))
            worksheet.column_dimensions[letter].width = min(
                max(widest + COLUMN_WIDTH_PADDING, COLUMN_WIDTH_MIN),
                COLUMN_WIDTH_MAX,
            )
        for row in worksheet.iter_rows():
            needed = ROW_HEIGHT_MIN
            for cell in row:
                text = "" if cell.value is None else str(cell.value)
                width = worksheet.column_dimensions[get_column_letter(cell.column)].width or COLUMN_WIDTH_MIN
                chars_per_line = max(int(width), 1)
                lines = max(1, (len(text) + chars_per_line - 1) // chars_per_line) if text else 1
                needed = max(needed, min(lines * ROW_HEIGHT_PER_LINE, ROW_HEIGHT_MAX))
            worksheet.row_dimensions[row[0].row].height = needed

    def _cell_text(self, value: object) -> str:
        if value is None:
            return ""
        text = str(value).strip()
        if text.lower() == "nan":
            return ""
        return text
