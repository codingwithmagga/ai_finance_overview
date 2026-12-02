"""Spreadsheets (.xlsx), read as the rows of one sheet.

An .xlsx file is a ZIP archive of XML files. Only the workbook, the shared
strings, the styles, and one sheet are read, in memory. Formulas are never
evaluated, only the values that the file stores. Document type definitions are
refused, so no entity can be declared. Every cell becomes text, which the same
rules read as for a CSV file; a date cell is written as the profile writes dates.
"""

import posixpath
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from xml.parsers import expat

from finance_overview.config import ImportLimits
from finance_overview.parsers import archive
from finance_overview.parsers.csv_profile import CsvProfile
from finance_overview.parsers.csv_statement import (
    SAMPLE_ROWS,
    Row,
    find_header,
    parse_rows,
)
from finance_overview.statements import (
    Location,
    ParseResult,
    Problem,
    StatementFileError,
)

ZIP_SIGNATURE = b"PK\x03\x04"
SPREADSHEET_SUFFIX = ".xlsx"
NAMESPACE_SEPARATOR = "}"
MAIN_NAMESPACES = (
    "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "http://purl.oclc.org/ooxml/spreadsheetml/main",
)
RELATIONSHIPS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE_RELATIONSHIPS = "http://schemas.openxmlformats.org/package/2006/relationships"
WORKBOOK = "xl/workbook.xml"
WORKBOOK_RELATIONSHIPS = "xl/_rels/workbook.xml.rels"
SHARED_STRINGS = "xl/sharedStrings.xml"
STYLES = "xl/styles.xml"
# Day 0 of the 1900 system, which counts the non-existent 29 February 1900.
EPOCH_1900 = date(1899, 12, 30)
EPOCH_1904 = date(1904, 1, 1)
# Number formats that Excel defines itself, and that show a date.
BUILTIN_DATE_FORMATS = frozenset({*range(14, 23), *range(27, 37), *range(45, 48)}) | (
    frozenset(range(50, 59))
)
CELL_REFERENCE = re.compile(r"([A-Z]{1,3})([0-9]{1,7})")
# Outside quotes, brackets, and escapes, these letters make a format a date.
DATE_LETTERS = re.compile(r"[dmyhs]", re.IGNORECASE)
QUOTED = re.compile(r'"[^"]*"|\[[^\]]*\]|\\.|_.|\*.')
OUTPUT_DATES = {
    "DD.MM.YYYY": "{d:02}.{m:02}.{y:04}",
    "DD.MM.YY": "{d:02}.{m:02}.{y2:02}",
    "YYYY-MM-DD": "{y:04}-{m:02}-{d:02}",
    "DD/MM/YYYY": "{d:02}/{m:02}/{y:04}",
    "MM/DD/YYYY": "{m:02}/{d:02}/{y:04}",
}
MAX_COLUMN_NUMBER = 16_384


@dataclass(frozen=True)
class Sheet:
    name: str
    path: str


@dataclass(frozen=True)
class SheetSample:
    sheets: tuple[str, ...]
    sheet: str
    rows: tuple[Row, ...]


def is_spreadsheet(data: bytes) -> bool:
    return data.startswith(ZIP_SIGNATURE)


def parse_xlsx(
    data: bytes, profile: CsvProfile, limits: ImportLimits | None = None
) -> ParseResult:
    limits = limits or ImportLimits()
    return parse_rows(_profile_rows(data, profile, limits), profile)


def header_matches(
    data: bytes, profile: CsvProfile, limits: ImportLimits | None = None
) -> bool:
    limits = limits or ImportLimits()
    try:
        find_header(_profile_rows(data, profile, limits), profile)
    except StatementFileError:
        return False
    return True


def sample(
    data: bytes, sheet: str | None = None, limits: ImportLimits | None = None
) -> SheetSample:
    """The names of the sheets and the first rows of one, to set up a profile."""
    limits = limits or ImportLimits()
    package = _Package(data, limits)
    sheets = package.sheets()
    chosen = _choose(sheets, sheet)
    rows: list[Row] = []
    for row in package.rows(chosen, DEFAULT_FORMAT):
        rows.append(row)
        if len(rows) == SAMPLE_ROWS:
            break
    return SheetSample(tuple(one.name for one in sheets), chosen.name, tuple(rows))


# A sample is shown to the user, who maps its columns before choosing a format.
DEFAULT_FORMAT = "YYYY-MM-DD"


def _profile_rows(
    data: bytes, profile: CsvProfile, limits: ImportLimits
) -> Iterator[Row]:
    if profile.sheet is None:
        raise ValueError("The profile describes a CSV file")
    package = _Package(data, limits)
    sheet = _choose(package.sheets(), profile.sheet)
    width = len(profile.header)
    rows = package.rows(sheet, profile.date_format, profile.decimal_separator)
    # A sheet leaves out empty cells at the end of a row.
    for row in rows:
        short = width - len(row.fields)
        yield Row(row.line, row.fields + ("",) * short) if short > 0 else row


def _choose(sheets: list[Sheet], name: str | None) -> Sheet:
    if name is None:
        return sheets[0]
    for sheet in sheets:
        if sheet.name == name:
            return sheet
    raise StatementFileError(Problem.SHEET_NOT_FOUND)


def _invalid(line: int | None = None, column: int | None = None) -> StatementFileError:
    return StatementFileError(
        Problem.INVALID_SPREADSHEET, Location(line=line, column=column)
    )


class _Package:
    """The parts of a workbook that are needed to read one sheet."""

    def __init__(self, data: bytes, limits: ImportLimits) -> None:
        self.limits = limits
        self.parts = archive.read_named(data, self._wanted, limits)

    @staticmethod
    def _wanted(name: str) -> bool:
        return name in (
            WORKBOOK,
            WORKBOOK_RELATIONSHIPS,
            SHARED_STRINGS,
            STYLES,
        ) or (name.startswith("xl/worksheets/") and name.endswith(".xml"))

    def _part(self, name: str) -> bytes | None:
        return self.parts.get(name)

    def sheets(self) -> list[Sheet]:
        workbook = self._part(WORKBOOK)
        relations = self._part(WORKBOOK_RELATIONSHIPS)
        if workbook is None or relations is None:
            raise _invalid()
        targets = _relationships(relations, self.limits)
        found: list[Sheet] = []
        for name, relation in _sheet_entries(workbook, self.limits):
            target = targets.get(relation)
            if target is None:
                raise _invalid()
            found.append(Sheet(name, target))
        if not found:
            raise _invalid()
        return found

    def rows(self, sheet: Sheet, date_format: str, decimal: str = ".") -> Iterator[Row]:
        content = self._part(sheet.path)
        if content is None:
            raise _invalid()
        workbook = self._part(WORKBOOK) or b""
        strings = self._part(SHARED_STRINGS)
        styles = self._part(STYLES)
        reader = _Cells(
            _shared_strings(strings, self.limits) if strings else [],
            _date_styles(styles, self.limits) if styles else frozenset(),
            EPOCH_1904 if _uses_1904(workbook, self.limits) else EPOCH_1900,
            date_format,
            decimal,
        )
        yield from _sheet_rows(content, reader, self.limits)


def _walk(
    data: bytes,
    limits: ImportLimits,
    start: Callable[[str, dict[str, str], str], None],
    end: Callable[[str], None],
    text: Callable[[str], None] | None = None,
) -> None:
    """Call back for every element; `start` also gets the namespace."""
    if len(data) > limits.max_file_bytes:
        raise StatementFileError(Problem.FILE_TOO_LARGE)
    parser = expat.ParserCreate(namespace_separator=NAMESPACE_SEPARATOR)
    parser.buffer_text = True
    count = 0
    depth = 0

    def here(problem: Problem) -> StatementFileError:
        return StatementFileError(problem, Location(line=parser.CurrentLineNumber))

    def on_start(qualified: str, attributes: dict[str, str]) -> None:
        nonlocal count, depth
        count += 1
        depth += 1
        if count > limits.max_elements or depth > limits.max_depth:
            raise here(Problem.TOO_COMPLEX)
        namespace, _, name = qualified.rpartition(NAMESPACE_SEPARATOR)
        start(name, attributes, namespace)

    def on_end(qualified: str) -> None:
        nonlocal depth
        depth -= 1
        end(qualified.rpartition(NAMESPACE_SEPARATOR)[2])

    def refuse_doctype(*_: object) -> None:
        raise here(Problem.DTD_NOT_ALLOWED)

    parser.StartElementHandler = on_start
    parser.EndElementHandler = on_end
    if text is not None:
        parser.CharacterDataHandler = text
    parser.StartDoctypeDeclHandler = refuse_doctype
    try:
        parser.Parse(data, True)
    except expat.ExpatError as error:
        location = Location(line=error.lineno, column=error.offset + 1)
        raise StatementFileError(Problem.NOT_WELL_FORMED, location) from None
    except (LookupError, ValueError):
        raise here(Problem.NOT_WELL_FORMED) from None


def _relationships(data: bytes, limits: ImportLimits) -> dict[str, str]:
    targets: dict[str, str] = {}

    def start(name: str, attributes: dict[str, str], namespace: str) -> None:
        if name != "Relationship" or namespace != PACKAGE_RELATIONSHIPS:
            return
        identifier, target = attributes.get("Id"), attributes.get("Target")
        if identifier is None or target is None or identifier in targets:
            raise _invalid()
        # Absolute targets start at the root of the package.
        path = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
        targets[identifier] = posixpath.normpath(path)

    _walk(data, limits, start, lambda _: None)
    return targets


def _sheet_entries(data: bytes, limits: ImportLimits) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []

    def start(name: str, attributes: dict[str, str], namespace: str) -> None:
        if name != "sheet" or namespace not in MAIN_NAMESPACES:
            return
        relation = attributes.get(f"{RELATIONSHIPS}{NAMESPACE_SEPARATOR}id")
        sheet_name = attributes.get("name")
        if relation is None or not sheet_name:
            raise _invalid()
        entries.append((sheet_name, relation))

    _walk(data, limits, start, lambda _: None)
    names = [name for name, _ in entries]
    if len(set(names)) != len(names):
        raise _invalid()
    return entries


def _uses_1904(workbook: bytes, limits: ImportLimits) -> bool:
    used = False

    def start(name: str, attributes: dict[str, str], namespace: str) -> None:
        nonlocal used
        if name == "workbookPr" and attributes.get("date1904") in ("1", "true"):
            used = True

    if workbook:
        _walk(workbook, limits, start, lambda _: None)
    return used


def _shared_strings(data: bytes, limits: ImportLimits) -> list[str]:
    strings: list[str] = []
    parts: list[str] = []
    # Phonetic hints are no part of the text.
    skipped = 0
    inside_text = False
    inside_item = False

    def start(name: str, attributes: dict[str, str], namespace: str) -> None:
        nonlocal skipped, inside_text, inside_item
        if namespace not in MAIN_NAMESPACES:
            return
        if name == "si":
            inside_item = True
            parts.clear()
        elif name == "rPh":
            skipped += 1
        elif name == "t" and inside_item and not skipped:
            inside_text = True

    def end(name: str) -> None:
        nonlocal skipped, inside_text, inside_item
        if name == "si":
            strings.append("".join(parts))
            inside_item = False
        elif name == "rPh":
            skipped -= 1
        elif name == "t":
            inside_text = False

    def text(content: str) -> None:
        if inside_text:
            parts.append(content)

    _walk(data, limits, start, end, text)
    return strings


def _date_styles(data: bytes, limits: ImportLimits) -> frozenset[int]:
    """The indexes of the cell styles whose number format shows a date."""
    custom: dict[int, bool] = {}
    formats: list[int] = []
    inside_cell_formats = False

    def start(name: str, attributes: dict[str, str], namespace: str) -> None:
        nonlocal inside_cell_formats
        if namespace not in MAIN_NAMESPACES:
            return
        if name == "numFmt":
            try:
                custom[int(attributes["numFmtId"])] = _is_date_code(
                    attributes["formatCode"]
                )
            except (KeyError, ValueError):
                raise _invalid() from None
        elif name == "cellXfs":
            inside_cell_formats = True
        elif name == "xf" and inside_cell_formats:
            try:
                formats.append(int(attributes.get("numFmtId", "0")))
            except ValueError:
                raise _invalid() from None

    def end(name: str) -> None:
        nonlocal inside_cell_formats
        if name == "cellXfs":
            inside_cell_formats = False

    _walk(data, limits, start, end)
    return frozenset(
        index
        for index, identifier in enumerate(formats)
        if custom.get(identifier, identifier in BUILTIN_DATE_FORMATS)
    )


def _is_date_code(code: str) -> bool:
    return DATE_LETTERS.search(QUOTED.sub("", code)) is not None


class _Cells:
    """Turns the stored value of a cell into the text that a CSV file would hold."""

    def __init__(
        self,
        strings: list[str],
        date_styles: frozenset[int],
        epoch: date,
        date_format: str,
        decimal: str,
    ) -> None:
        self.strings = strings
        self.date_styles = date_styles
        self.epoch = epoch
        self.date_format = date_format
        self.decimal = decimal

    def text(self, kind: str, style: int, value: str, line: int, column: int) -> str:
        if kind == "s":
            try:
                return self.strings[int(value)]
            except (ValueError, IndexError):
                raise _invalid(line, column) from None
        if kind in ("str", "inlineStr", "d"):
            return value
        if kind in ("n", ""):
            return self._number(value, style, line, column)
        # Booleans and error values cannot be read as a detail of a transaction.
        raise _invalid(line, column)

    def _number(self, value: str, style: int, line: int, column: int) -> str:
        if not value.strip():
            return ""
        try:
            number = Decimal(value.strip())
        except InvalidOperation:
            raise _invalid(line, column) from None
        if not number.is_finite():
            raise _invalid(line, column)
        if style in self.date_styles:
            return self._date(number, line, column)
        return format(number, "f").replace(".", self.decimal)

    def _date(self, number: Decimal, line: int, column: int) -> str:
        try:
            day = self.epoch + timedelta(days=int(number))
        except OverflowError:
            raise _invalid(line, column) from None
        return OUTPUT_DATES[self.date_format].format(
            d=day.day, m=day.month, y=day.year, y2=day.year % 100
        )


def _column_number(letters: str) -> int:
    number = 0
    for letter in letters:
        number = number * 26 + ord(letter) - ord("A") + 1
    return number


@dataclass(frozen=True)
class _CellHead:
    kind: str
    style: int
    column: int


def _sheet_rows(data: bytes, cells: _Cells, limits: ImportLimits) -> Iterator[Row]:
    """All rows of the sheet. The sheet is read completely before the first."""
    rows: list[Row] = []
    current: dict[int, str] = {}
    row_number = 0
    head: _CellHead | None = None
    in_value = False
    in_inline_text = 0
    buffer: list[str] = []

    def start(name: str, attributes: dict[str, str], namespace: str) -> None:
        nonlocal row_number, head, in_value, in_inline_text
        if namespace not in MAIN_NAMESPACES:
            return
        if name == "row":
            row_number = _next_row(row_number, attributes.get("r"))
            if len(rows) >= limits.max_csv_rows:
                raise StatementFileError(Problem.TOO_COMPLEX, Location(line=row_number))
            current.clear()
        elif name == "c":
            head = _cell_head(attributes, row_number)
            if head.column > limits.max_csv_columns:
                raise StatementFileError(Problem.TOO_COMPLEX, Location(line=row_number))
            buffer.clear()
        elif name == "v" and head:
            in_value = True
        elif name == "t" and head and head.kind == "inlineStr":
            in_inline_text += 1

    def end(name: str) -> None:
        nonlocal in_value, in_inline_text, head
        if name == "v":
            in_value = False
        elif name == "t" and in_inline_text:
            in_inline_text -= 1
        elif name == "c" and head:
            if head.column in current:
                raise _invalid(row_number, head.column)
            current[head.column] = cells.text(
                head.kind, head.style, "".join(buffer), row_number, head.column
            )
            head = None
        elif name == "row":
            rows.append(Row(row_number, _fields(current)))

    def text(content: str) -> None:
        if in_value or in_inline_text:
            buffer.append(content)

    _walk(data, limits, start, end, text)
    return iter(rows)


def _next_row(previous: int, written: str | None) -> int:
    if written is None:
        return previous + 1
    try:
        number = int(written)
    except ValueError:
        raise _invalid() from None
    if number <= previous:
        raise _invalid(number)
    return number


def _cell_head(attributes: dict[str, str], row: int) -> _CellHead:
    reference = CELL_REFERENCE.fullmatch(attributes.get("r", ""))
    if reference is None or int(reference[2]) != row:
        raise _invalid(row)
    column = _column_number(reference[1])
    if column > MAX_COLUMN_NUMBER:
        raise _invalid(row)
    try:
        style = int(attributes.get("s", "0"))
    except ValueError:
        raise _invalid(row, column) from None
    return _CellHead(attributes.get("t", "n"), style, column)


def _fields(cells: dict[int, str]) -> tuple[str, ...]:
    """The cells as one row, with empty cells in the gaps."""
    last = max((number for number, value in cells.items() if value.strip()), default=0)
    return tuple(cells.get(number, "") for number in range(1, last + 1))
