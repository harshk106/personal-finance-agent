"""Read bank and card statements (CSV, XLSX) into validated rows.

Nothing is guessed: a row that cannot be read exactly is reported as an error, and a file whose
debits cannot be told from its credits is refused.
"""

import csv
import io
import re
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook

MAX_ROWS = 10_000
_HEADER_SEARCH_ROWS = 40
_PAISA = Decimal("0.01")
_MAX_AMOUNT = Decimal("9999999999999999.99")

# Aliases are in order of preference.
_COLUMNS = {
    "date": ("transaction date", "txn date", "tran date", "date", "posting date", "value date",
             "value dt"),
    "description": ("narration", "description", "particulars", "transaction remarks",
                    "transaction details", "details", "remarks"),
    "debit": ("debit", "debit amount", "debit amt", "withdrawal", "withdrawals", "withdrawal amt",
              "withdrawal amount", "dr"),
    "credit": ("credit", "credit amount", "credit amt", "deposit", "deposits", "deposit amt",
               "deposit amount", "cr"),
    "amount": ("amount", "transaction amount", "amt"),
    "type": ("dr cr", "cr dr", "debit credit", "type", "transaction type"),
    "reference": ("chq ref no", "ref no cheque no", "ref no", "reference no", "reference number",
                  "reference", "utr", "utr no", "transaction id", "chq no", "cheque no"),
}  # fmt: skip
_DATE_FORMATS = (
    "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y", "%Y-%m-%d",
    "%d-%b-%Y", "%d %b %Y", "%d/%b/%Y", "%d-%b-%y", "%d %b %y",
)  # fmt: skip


class StatementError(Exception):
    """The file as a whole cannot be imported. The message is safe to show to the user."""


@dataclass(frozen=True)
class ParsedRow:
    transaction_date: date
    amount: Decimal
    direction: str
    raw_description: str
    reference: str | None


@dataclass(frozen=True)
class RowError:
    row: int
    reason: str


@dataclass(frozen=True)
class ParsedStatement:
    file_type: str
    rows: list[ParsedRow]
    errors: list[RowError]


def parse_statement(file_name: str, content: bytes) -> ParsedStatement:
    extension = file_name.lower().rsplit(".", 1)[-1]
    if extension == "csv":
        file_type, table = "CSV", _read_csv(content)
    elif extension == "xlsx":
        file_type, table = "XLSX", _read_xlsx(content)
    else:
        raise StatementError("Upload a .csv or .xlsx statement. PDF is not supported yet.")

    header_index, columns = _find_header(table)
    data = table[header_index + 1 :]
    if len(data) > MAX_ROWS:
        raise StatementError(f"The statement has more than {MAX_ROWS} rows. Split it and retry.")
    if "amount" in columns and "type" not in columns:
        _require_signed_amounts(data, columns["amount"])

    rows: list[ParsedRow] = []
    errors: list[RowError] = []
    for number, cells in enumerate(data, start=header_index + 2):
        try:
            row = _parse_row(cells, columns)
        except ValueError as error:
            errors.append(RowError(number, str(error)))
            continue
        if row:
            rows.append(row)
    if not rows and not errors:
        raise StatementError("No transactions were found below the column headings.")
    return ParsedStatement(file_type, rows, errors)


def _read_csv(content: bytes) -> list[list[object]]:
    if b"\x00" in content:
        raise StatementError("This is not a plain text CSV file.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    try:
        return [list(row) for row in csv.reader(io.StringIO(text, newline=""))]
    except csv.Error:
        raise StatementError("The CSV file is damaged and cannot be read.") from None


def _read_xlsx(content: bytes) -> list[list[object]]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 50_000_000:
                raise StatementError("The spreadsheet is too large when unpacked.")
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        table: list[list[object]] = []
        for row in workbook.worksheets[0].iter_rows(values_only=True):
            table.append(list(row))
            if len(table) > MAX_ROWS + _HEADER_SEARCH_ROWS:
                break
        return table
    except StatementError:
        raise
    except Exception:  # openpyxl raises many unrelated types for damaged files
        raise StatementError("The Excel file is damaged or password protected.") from None


def _normalise_heading(value: object) -> str:
    heading = re.sub(r"\(.*?\)", " ", str(value or "").lower())
    words = re.sub(r"[^a-z0-9]+", " ", heading).split()
    return " ".join(word for word in words if word not in ("inr", "rs"))


def _find_header(table: list[list[object]]) -> tuple[int, dict[str, int]]:
    for index, cells in enumerate(table[:_HEADER_SEARCH_ROWS]):
        headings = [_normalise_heading(cell) for cell in cells]
        columns: dict[str, int] = {}
        for name, aliases in _COLUMNS.items():
            for alias in aliases:
                if alias in headings:
                    columns[name] = headings.index(alias)
                    break
        two_columns = "debit" in columns and "credit" in columns
        if "date" in columns and "description" in columns and (two_columns or "amount" in columns):
            for unused in ("amount", "type") if two_columns else ("debit", "credit"):
                columns.pop(unused, None)
            return index, columns
    raise StatementError(
        "Column headings not found. The file needs a date, a description, and either debit and "
        "credit columns or an amount column."
    )


def _require_signed_amounts(data: list[list[object]], column: int) -> None:
    for cells in data:
        value = str(_cell(cells, column)).strip()
        if value.startswith("-") or re.search(r"(?i)(dr|cr)\.?\)?$", value):
            return
    raise StatementError(
        "Cannot tell money in from money out: the amount column has no minus signs, Dr/Cr "
        "markers or type column."
    )


def _cell(cells: list[object], index: int | None) -> object:
    if index is None or index >= len(cells):
        return ""
    return "" if cells[index] is None else cells[index]


def _parse_row(cells: list[object], columns: dict[str, int]) -> ParsedRow | None:
    money = [name for name in ("debit", "credit", "amount") if name in columns]
    if not any(str(_cell(cells, columns[name])).strip() for name in money):
        return None  # blank lines, separators and notes
    raw_date = _cell(cells, columns["date"])
    description = str(_cell(cells, columns["description"])).replace("\x00", "")
    if not str(raw_date).strip().strip("*- "):
        raise ValueError("Date is missing")
    if not description.strip():
        raise ValueError("Description is missing")
    transaction_date = _parse_date(raw_date)

    if "debit" in columns:
        debit = _parse_amount(_cell(cells, columns["debit"]))[0]
        credit = _parse_amount(_cell(cells, columns["credit"]))[0]
        if bool(debit) == bool(credit):
            raise ValueError("Exactly one of debit and credit must have an amount")
        amount, direction = (debit, "DEBIT") if debit else (credit, "CREDIT")
        if amount < 0:
            raise ValueError("Negative amount in a debit or credit column")
    else:
        signed, marker = _parse_amount(_cell(cells, columns["amount"]))
        if "type" in columns:
            marker = _parse_type(_cell(cells, columns["type"]))
        if signed is None:
            raise ValueError("Amount is missing")
        amount = abs(signed)
        direction = marker or ("DEBIT" if signed < 0 else "CREDIT")

    if not amount:
        raise ValueError("Amount is zero")
    reference = str(_cell(cells, columns.get("reference"))).replace("\x00", "").strip()
    return ParsedRow(transaction_date, amount, direction, description, reference or None)


def _parse_date(value: object) -> date:
    if isinstance(value, datetime):
        parsed = value.date()
    elif isinstance(value, date):
        parsed = value
    else:
        text = re.sub(r"\s+\d{1,2}:\d{2}(:\d{2})?(\s*[AaPp][Mm])?$", "", str(value).strip())
        for pattern in _DATE_FORMATS:
            try:
                parsed = datetime.strptime(text, pattern).date()
                break
            except ValueError:
                continue
        else:
            raise ValueError("Date format not recognised (day must come before month)")
    if not 1990 <= parsed.year <= 2100:
        raise ValueError("Date is out of range")
    return parsed


def _parse_amount(value: object) -> tuple[Decimal | None, str | None]:
    """Return (amount, direction marker). The amount is None for an empty cell."""
    marker = None
    if isinstance(value, int | float | Decimal) and not isinstance(value, bool):
        number = Decimal(str(value))
        # Excel stores numbers as binary floats; allow that noise and nothing more.
        if number.is_finite() and abs(number) <= _MAX_AMOUNT:
            if abs(number - round(number, 2)) < Decimal("0.000001"):
                number = round(number, 2)
    else:
        text = re.sub(r"(?i)inr|rs\.|₹|,|\s", "", str(value))
        if text in ("", "-"):
            return None, None
        if found := re.search(r"(?i)\(?(dr|cr)\.?\)?$", text):
            marker = _parse_type(found.group(1))
            text = text[: found.start()]
        if not re.fullmatch(r"-?\d+(\.\d+)?", text):
            raise ValueError("Amount is not a number")
        number = Decimal(text)
    try:
        if not number.is_finite() or abs(number) > _MAX_AMOUNT or number != number.quantize(_PAISA):
            raise ValueError("Amount is too large or has more than two decimal places")
    except InvalidOperation:
        raise ValueError("Amount is not a number") from None
    return number.quantize(_PAISA), marker


def _parse_type(value: object) -> str:
    text = str(value).strip().lower().rstrip(".")
    if text in ("dr", "d", "debit", "withdrawal"):
        return "DEBIT"
    if text in ("cr", "c", "credit", "deposit"):
        return "CREDIT"
    raise ValueError("Debit/credit type not recognised")
