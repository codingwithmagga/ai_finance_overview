"""Invented spreadsheets (.xlsx), built from the parts that the parser reads."""

import io
import zipfile
from datetime import date

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RELATIONSHIPS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships"
EXCEL_EPOCH = date(1899, 12, 30)
# The index of the style whose number format is a date, in `styles()`.
DATE_STYLE = 1

HEADER = (
    "TransactionDate",
    "Text",
    "Type",
    "Currency Amount",
    "Currency Rate",
    "Currency",
    "Amount",
    "Merchant Area",
    "Merchant Category",
    "BookDate",
    "ValueDate",
)


class Day:
    """A cell that holds a date, stored as a serial number with a date style."""

    def __init__(self, day: date) -> None:
        self.serial = (day - EXCEL_EPOCH).days


def _letters(number: int) -> str:
    letters = ""
    while number:
        number, rest = divmod(number - 1, 26)
        letters = chr(ord("A") + rest) + letters
    return letters


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _cell(reference: str, value: object, strings: list[str]) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, Day):
        return f'<c r="{reference}" s="{DATE_STYLE}"><v>{value.serial}</v></c>'
    if isinstance(value, bool):
        return f'<c r="{reference}" t="b"><v>{int(value)}</v></c>'
    if isinstance(value, str):
        strings.append(value)
        return f'<c r="{reference}" t="s"><v>{len(strings) - 1}</v></c>'
    return f'<c r="{reference}"><v>{value}</v></c>'


def sheet_xml(rows: list[tuple[object, ...]], strings: list[str]) -> str:
    body = ""
    for number, fields in enumerate(rows, start=1):
        cells = "".join(
            _cell(f"{_letters(column)}{number}", value, strings)
            for column, value in enumerate(fields, start=1)
        )
        body += f'<row r="{number}">{cells}</row>'
    return (
        f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{MAIN}">'
        f"<sheetData>{body}</sheetData></worksheet>"
    )


def styles() -> str:
    return (
        f'<?xml version="1.0"?><styleSheet xmlns="{MAIN}">'
        '<numFmts count="1"><numFmt numFmtId="164" formatCode="d\\.m\\.yyyy"/>'
        "</numFmts>"
        '<cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="164"/></cellXfs>'
        "</styleSheet>"
    )


def workbook(
    sheets: dict[str, list[tuple[object, ...]]],
    parts: dict[str, str] | None = None,
) -> bytes:
    """A workbook with these sheets; `parts` replace or add whole files."""
    strings: list[str] = []
    sheet_files = {
        f"xl/worksheets/sheet{number}.xml": sheet_xml(rows, strings)
        for number, rows in enumerate(sheets.values(), start=1)
    }
    entries = "".join(
        f'<sheet name="{_escape(name)}" sheetId="{number}" r:id="rId{number}"/>'
        for number, name in enumerate(sheets, start=1)
    )
    relations = "".join(
        f'<Relationship Id="rId{number}" Target="worksheets/sheet{number}.xml"/>'
        for number in range(1, len(sheets) + 1)
    )
    shared = "".join(f"<si><t>{_escape(text)}</t></si>" for text in strings)
    files = {
        "xl/workbook.xml": (
            f'<workbook xmlns="{MAIN}" xmlns:r="{RELATIONSHIPS}">'
            f"<sheets>{entries}</sheets></workbook>"
        ),
        "xl/_rels/workbook.xml.rels": (
            f'<Relationships xmlns="{PACKAGE}">{relations}</Relationships>'
        ),
        "xl/sharedStrings.xml": f'<sst xmlns="{MAIN}">{shared}</sst>',
        "xl/styles.xml": styles(),
        **sheet_files,
        **(parts or {}),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def card_row(
    purchase: object = "4.5.2026",
    text: str = "Test2",
    kind: str = "Einkauf",
    original: object = "-555,12",
    rate: object = 1,
    currency: str = "EUR",
    amount: object = "-555,12",
    area: str = "Rotterdam",
    category: str = "RECREATION SERVICES",
    booked: object = "4.5.2026",
    value: object = "4.5.2026",
) -> tuple[object, ...]:
    return (
        purchase, text, kind, original, rate, currency, amount, area, category,
        booked, value,
    )  # fmt: skip


def card_export(*rows: tuple[object, ...], name: str = "transactions") -> bytes:
    return workbook({name: [HEADER, *rows]})
