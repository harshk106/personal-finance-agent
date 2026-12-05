from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
import xlwt
from openpyxl import Workbook

from app.ingestion.parser import StatementError, parse_statement
from app.services.categorisation import classify


def _csv(*lines: str) -> bytes:
    return "\n".join(lines).encode()


def test_reads_bank_layout_with_preamble_and_footer() -> None:
    result = parse_statement(
        "statement.csv",
        _csv(
            "Sample Bank,,,,",
            "Account statement,,,,",
            "Txn Date,Narration,Ref No.,Withdrawal Amt. (INR),Deposit Amt. (INR)",
            '05/11/2026,SALARY,R1,,"1,00,000.00"',
            "06-Nov-2026,TEA,,50,",
            ",,,,",
            "End of statement,,,,",
        ),
    )

    assert result.errors == []
    assert [(r.transaction_date, r.amount, r.direction) for r in result.rows] == [
        (date(2026, 11, 5), Decimal("100000.00"), "CREDIT"),
        (date(2026, 11, 6), Decimal("50.00"), "DEBIT"),
    ]


@pytest.mark.parametrize(
    "lines",
    [
        ("Date,Description,Amount", "05/11/2026,A,-10.00", "05/11/2026,B,20.00"),
        ("Date,Description,Amount", "05/11/2026,A,10.00 Dr", "05/11/2026,B,20.00 Cr"),
        ("Date,Description,Amount,Dr/Cr", "05/11/2026,A,10.00,DR", "05/11/2026,B,20.00,CR"),
    ],
    ids=["signed", "suffix", "type column"],
)
def test_single_amount_column_layouts(lines: tuple[str, ...]) -> None:
    rows = parse_statement("s.csv", _csv(*lines)).rows

    assert [(r.amount, r.direction) for r in rows] == [
        (Decimal("10.00"), "DEBIT"),
        (Decimal("20.00"), "CREDIT"),
    ]


def test_bad_rows_are_reported_and_not_guessed() -> None:
    result = parse_statement(
        "s.csv",
        _csv(
            "Date,Description,Debit,Credit",
            "31/02/2026,Impossible date,10,",
            "05/11/2026,Both sides,10,10",
            "05/11/2026,Too precise,10.005,",
            "05/11/2026,Not a number,ten,",
            ",No date,10,",
            "05/11/2026,Good,10,",
        ),
    )

    assert [error.row for error in result.errors] == [2, 3, 4, 5, 6]
    assert len(result.rows) == 1


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("s.pdf", b"%PDF", "PDF is not supported"),
        ("s.csv", b"a,b,c\n1,2,3", "Column headings not found"),
        ("s.csv", b"Date,Description,Amount\n05/11/2026,A,10", "Cannot tell money in"),
        ("s.csv", b"Date,Description,Debit,Credit", "No transactions"),
        ("s.csv", b"\x00\x01", "not a plain text"),
        ("s.xlsx", b"not a zip", "damaged"),
    ],
)
def test_unusable_files_are_refused(name: str, content: bytes, message: str) -> None:
    with pytest.raises(StatementError, match=message):
        parse_statement(name, content)


def test_reads_excel_without_losing_paise() -> None:
    workbook = Workbook()
    workbook.active.append(["Date", "Description", "Debit", "Credit"])
    workbook.active.append([date(2026, 11, 5), "Charge", 0.1 + 0.2, None])
    buffer = BytesIO()
    workbook.save(buffer)

    row = parse_statement("s.xlsx", buffer.getvalue()).rows[0]

    assert (row.transaction_date, row.amount) == (date(2026, 11, 5), Decimal("0.30"))


@pytest.mark.parametrize(
    ("description", "direction", "account", "expected"),
    [
        ("UPI-SWIGGY", "DEBIT", "SAVINGS", ("EXPENSE", "Food & Dining")),
        ("SWIGGY INSTAMART", "DEBIT", "SAVINGS", ("EXPENSE", "Groceries")),
        ("SMS CHARGES", "DEBIT", "SAVINGS", ("FEE", "Fees & Charges")),
        ("SCHOOL FEES", "DEBIT", "SAVINGS", ("EXPENSE", "Education")),
        ("SELF TRANSFER", "DEBIT", "SAVINGS", ("TRANSFER", "Own Account Transfer")),
        ("CREDIT CARD PAYMENT", "DEBIT", "SAVINGS", ("TRANSFER", "Credit Card Payment")),
        ("PAYMENT RECEIVED", "CREDIT", "CREDIT_CARD", ("TRANSFER", "Credit Card Payment")),
        ("AMAZON", "CREDIT", "CREDIT_CARD", ("REFUND", "Shopping")),
        ("AMAZON REFUND", "CREDIT", "SAVINGS", ("REFUND", "Shopping")),
        ("NOV SALARY", "CREDIT", "SAVINGS", ("INCOME", "Salary")),
        ("STEAM STORE", "DEBIT", "SAVINGS", ("EXPENSE", None)),
        ("CURRENT TRANSFER", "DEBIT", "SAVINGS", ("EXPENSE", None)),
    ],
)
def test_categorisation_rules(
    description: str, direction: str, account: str, expected: tuple[str, str | None]
) -> None:
    result = classify(description, direction, account)

    assert (result.transaction_type, result.category) == expected


def _xls() -> bytes:
    book = xlwt.Workbook()
    sheet = book.add_sheet("Statement")
    dated = xlwt.easyxf(num_format_str="DD/MM/YYYY")
    for column, heading in enumerate(["Date", "Narration", "Ref No", "Withdrawal", "Deposit"]):
        sheet.write(1, column, heading)
    sheet.write(0, 0, "Sample Bank")
    sheet.write(2, 0, date(2026, 11, 5), dated)
    sheet.write(2, 1, "TEA STALL")
    sheet.write(2, 2, 1001)
    sheet.write(2, 3, 50.1)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def test_reads_old_excel_files() -> None:
    result = parse_statement("s.xls", _xls())

    assert (result.file_type, result.errors) == ("XLS", [])
    row = result.rows[0]
    assert (row.transaction_date, row.amount, row.direction, row.reference) == (
        date(2026, 11, 5),
        Decimal("50.10"),
        "DEBIT",
        "1001",
    )


def test_reads_tab_separated_text_named_xls() -> None:
    content = b"Date\tNarration\tDebit\tCredit\n05/11/2026\tTEA\t50.00\t\n"

    assert parse_statement("s.xls", content).rows[0].amount == Decimal("50.00")


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"<html><table></table></html>", "web page"),
        (b"not a spreadsheet", "cannot be read"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 broken", "damaged"),
    ],
)
def test_unreadable_xls_files_are_refused(content: bytes, reason: str) -> None:
    with pytest.raises(StatementError, match=reason):
        parse_statement("s.xls", content)


@pytest.mark.parametrize("newest_first", [False, True])
def test_closing_balance_is_the_latest_rows(newest_first: bool) -> None:
    rows = ["05/11/2026,A,10,,990.00", "07/11/2026,B,,5,995.00"]
    if newest_first:
        rows.reverse()

    result = parse_statement("s.csv", _csv("Date,Narration,Debit,Credit,Balance", *rows))

    assert result.closing_balance == (Decimal("995.00"), date(2026, 11, 7))
