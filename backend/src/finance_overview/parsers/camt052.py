"""camt.052 account reports, message versions 001.02 and 001.08.

Accepts one XML file or a ZIP archive of them.
"""

import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, fields, replace
from datetime import date

from finance_overview.config import ImportLimits
from finance_overview.money import InvalidAmount, InvalidCurrency, Money, parse_amount
from finance_overview.parsers.archive import is_archive, read_members
from finance_overview.parsers.xml_tree import Element, read_xml
from finance_overview.statements import (
    Balance,
    Location,
    Notice,
    NoticeCode,
    ParsedTransaction,
    ParseResult,
    Period,
    Problem,
    Statement,
    StatementFileError,
    TransactionStatus,
)

NAMESPACE_PREFIX = "urn:iso:std:iso:20022:tech:xsd:camt.052."
# Whether the version wraps statuses in <Cd> and parties in <Pty>.
VERSIONS = {"001.02": False, "001.08": True}
STATUSES = {"BOOK": TransactionStatus.BOOKED, "PDNG": TransactionStatus.PENDING}
DEBIT = "DBIT"
CREDIT = "CRDT"
BOOLEANS = {"true": True, "1": True, "false": False, "0": False}
# In order of preference.
OPENING_BALANCES = ("OPBD", "PRCD")
CLOSING_BALANCES = ("CLBD",)
# What banks write when there is no reference.
NO_END_TO_END_REFERENCE = "NOTPROVIDED"
NO_BANK_REFERENCE = "NONREF"
SEPA_SCHEME = "SEPA"

ZONE = r"(Z|[+-][0-9]{2}:[0-9]{2})?"
DATE_PATTERNS = {
    "Dt": re.compile(rf"([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}){ZONE}"),
    "DtTm": re.compile(
        r"([0-9]{4}-[0-9]{2}-[0-9]{2})"
        rf"T[0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}(\.[0-9]+)?{ZONE}"
    ),
}


@dataclass(frozen=True)
class Details:
    """What a transaction detail says about one transaction."""

    counterparty_name: str | None = None
    counterparty_iban: str | None = None
    purpose: str | None = None
    end_to_end_reference: str | None = None
    mandate_reference: str | None = None
    creditor_id: str | None = None
    bank_reference: str | None = None


def parse_camt052(data: bytes, limits: ImportLimits | None = None) -> ParseResult:
    """Read all reports of a file or archive, or fail as a whole."""
    limits = limits or ImportLimits()
    if is_archive(data):
        files = read_members(data, ".xml", limits)
    else:
        files = iter([(None, data)])

    statements: list[Statement] = []
    notices: list[Notice] = []
    position = 0
    for number, content in files:
        try:
            reader = _FileReader(content, limits, number, position)
            statements.extend(reader.statements())
        except StatementFileError as error:
            raise error.within(file=number) from None
        notices.extend(reader.notices)
        position = reader.position
    return ParseResult(tuple(statements), tuple(notices))


class _FileReader:
    def __init__(
        self, data: bytes, limits: ImportLimits, file: int | None, position: int
    ) -> None:
        self.document = read_xml(data, limits, collect=("Ntry",))
        self.file = file
        # The position of the next transaction.
        self.position = position
        self.entries = 0
        self.notices: list[Notice] = []
        version = self.document.namespace.removeprefix(NAMESPACE_PREFIX)
        if (
            self.document.root.name != "Document"
            or not self.document.namespace.startswith(NAMESPACE_PREFIX)
            or version not in VERSIONS
        ):
            location = Location(line=self.document.root.line)
            raise StatementFileError(Problem.UNSUPPORTED_FORMAT, location)
        self.wrapped = VERSIONS[version]

    def statements(self) -> list[Statement]:
        message = self.document.root.require("BkToCstmrAcctRpt")
        reports = message.all("Rpt")
        if not reports:
            message.require("Rpt")
        self._check_that_all_entries_are_read(reports)
        return [self._statement(report) for report in reports]

    def _check_that_all_entries_are_read(self, reports: list[Element]) -> None:
        read = {entry for report in reports for entry in report.all("Ntry")}
        for entry in self.document.collected["Ntry"]:
            if entry not in read:
                # Its path may hold names from the file, so only the line is told.
                location = Location(line=entry.line, element="Ntry")
                raise StatementFileError(Problem.UNEXPECTED_ELEMENT, location)

    def _statement(self, report: Element) -> Statement:
        own_iban = _iban(report.find("Acct"))
        balances = _balances(report)
        transactions: list[ParsedTransaction] = []
        for entry in report.all("Ntry"):
            self.entries += 1
            try:
                transactions.extend(self._entry(entry, own_iban))
            except StatementFileError as error:
                raise error.within(entry=self.entries) from None
        return Statement(
            account_iban=own_iban,
            opening_balance=_preferred(balances, OPENING_BALANCES),
            closing_balance=_preferred(balances, CLOSING_BALANCES),
            transactions=tuple(transactions),
            period=_period(report.find("FrToDt")),
        )

    def _entry(
        self, entry: Element, own_iban: str | None
    ) -> Iterator[ParsedTransaction]:
        amount = _signed_amount(entry.require("Amt"), _direction(entry))
        reversal = _boolean(entry.find("RvslInd"))
        status = self._status(entry)
        booking_date = _optional_date(entry.find("BookgDt"))
        if booking_date is None and status is TransactionStatus.BOOKED:
            entry.require("BookgDt")
        value_date = _optional_date(entry.find("ValDt"))
        reference = _reference(entry, NO_BANK_REFERENCE, "AcctSvcrRef")

        blocks = entry.all("NtryDtls")
        elements = [detail for block in blocks for detail in block.all("TxDtls")]
        announced = sum(_announced_transactions(block) for block in blocks)
        details = [
            self._details(element, _direction(element, entry), reversal, own_iban)
            for element in elements
        ]
        amounts = _split(entry, amount, elements) if len(elements) > 1 else None

        if amounts is not None:
            own = _without_shared_references(details, reference)
            parts = list(zip(amounts, own, strict=True))
        else:
            if len(elements) > 1 or announced > max(len(elements), 1):
                self._report(NoticeCode.BATCH_NOT_SPLIT, entry)
            # Details that are missing might say something else.
            whole = _common(details) if announced <= len(details) else Details()
            if reference is not None:
                # The reference of an entry that stays whole identifies it best.
                whole = replace(whole, bank_reference=reference)
            parts = [(amount, whole)]

        for part, detail in parts:
            yield ParsedTransaction(
                position=self.position,
                status=status,
                amount=part,
                reversal=reversal,
                booking_date=booking_date,
                value_date=value_date,
                **vars(detail),
            )
            self.position += 1

    def _report(self, code: NoticeCode, entry: Element) -> None:
        """Add a notice about the next transaction."""
        location = Location(file=self.file, line=entry.line, entry=self.entries)
        self.notices.append(Notice(code, self.position, location))

    def _status(self, entry: Element) -> TransactionStatus:
        element = entry.require("Sts")
        code = element.text("Cd") if self.wrapped else element.value
        if code not in STATUSES:
            # Includes information entries, which are neither booked nor pending.
            raise element.error(Problem.UNSUPPORTED_STATUS)
        return STATUSES[code]

    def _details(
        self, detail: Element, direction: str, reversal: bool, own_iban: str | None
    ) -> Details:
        parties = detail.find("RltdPties")
        counterparty = creditor_id = iban = None
        if parties is not None:
            role = _counterparty_role(parties, direction, reversal, own_iban)
            party = self._party(parties, role)
            counterparty = None if party is None else party.text("Nm")
            iban = _iban(parties.find(f"{role}Acct"))
            creditor = self._party(parties, "Cdtr")
            creditor_id = None if creditor is None else _creditor_id(creditor)
        remittance = detail.find("RmtInf")
        lines = [] if remittance is None else remittance.all("Ustrd")
        references = detail.find("Refs")
        end_to_end = mandate = bank = None
        if references is not None:
            end_to_end = _reference(references, NO_END_TO_END_REFERENCE, "EndToEndId")
            mandate = references.text("MndtId")
            bank = _reference(references, NO_BANK_REFERENCE, "AcctSvcrRef")
        return Details(
            counterparty_name=counterparty,
            counterparty_iban=iban,
            purpose="\n".join(line.value for line in lines if line.value) or None,
            end_to_end_reference=end_to_end,
            mandate_reference=mandate,
            creditor_id=creditor_id,
            bank_reference=bank,
        )

    def _party(self, parties: Element, role: str) -> Element | None:
        return parties.find(role, "Pty") if self.wrapped else parties.find(role)


def _counterparty_role(
    parties: Element, direction: str, reversal: bool, own_iban: str | None
) -> str:
    """Whether the other side is the debtor ("Dbtr") or the creditor ("Cdtr")."""
    debtor = _iban(parties.find("DbtrAcct"))
    creditor = _iban(parties.find("CdtrAcct"))
    if own_iban is not None and debtor != creditor:
        if debtor == own_iban:
            return "Cdtr"
        if creditor == own_iban:
            return "Dbtr"
    # A reversal keeps the parties of the original, which had the other direction.
    originally_debit = (direction == DEBIT) != reversal
    return "Cdtr" if originally_debit else "Dbtr"


def _creditor_id(creditor: Element) -> str | None:
    identification = creditor.find("Id", "PrvtId")
    if identification is None:
        return None
    others = identification.all("Othr")
    sepa = [o for o in others if o.text("SchmeNm", "Prtry") == SEPA_SCHEME]
    if sepa:
        return sepa[0].text("Id")
    if len(others) == 1 and others[0].find("SchmeNm") is None:
        return others[0].text("Id")
    return None


def _announced_transactions(block: Element) -> int:
    element = block.find("Btch", "NbOfTxs")
    if element is None:
        return 0
    # At most 15 digits, as in the schema.
    if not re.fullmatch(r"[0-9]{1,15}", element.value):
        raise element.error(Problem.INVALID_VALUE)
    return int(element.value)


def _split(entry: Element, total: Money, details: list[Element]) -> list[Money] | None:
    """The amounts of the details, if they add up to the entry."""
    amounts = []
    for detail in details:
        stated = (detail.find("Amt"), detail.find("AmtDtls", "TxAmt", "Amt"))
        # Different currencies are never added up.
        matching = [
            element
            for element in stated
            if element is not None and element.attributes.get("Ccy") == total.currency
        ]
        if not matching:
            return None
        amounts.append(_signed_amount(matching[0], _direction(detail, entry)))
    if sum(amount.amount_minor for amount in amounts) != total.amount_minor:
        return None
    return amounts


def _common(details: list[Details]) -> Details:
    """What all details agree on."""
    if not details:
        return Details()
    return Details(
        **{
            field.name: getattr(details[0], field.name)
            for field in fields(Details)
            if len({getattr(d, field.name) for d in details}) == 1
        }
    )


def _without_shared_references(
    parts: list[Details], entry_reference: str | None
) -> list[Details]:
    """A reference that several transactions have cannot identify one of them."""
    uses = Counter(part.bank_reference for part in parts)
    uses[entry_reference] += 1
    return [
        part if uses[part.bank_reference] == 1 else replace(part, bank_reference=None)
        for part in parts
    ]


def _direction(element: Element, fallback: Element | None = None) -> str:
    """Whether money arrives or leaves; details may inherit it from the entry."""
    indicator = element.find("CdtDbtInd")
    if indicator is None:
        if fallback is not None:
            return _direction(fallback)
        indicator = element.require("CdtDbtInd")
    if indicator.value not in (CREDIT, DEBIT):
        raise indicator.error(Problem.INVALID_VALUE)
    return indicator.value


def _signed_amount(element: Element, direction: str) -> Money:
    # The schema allows no sign: the direction gives it.
    if element.value.startswith(("+", "-")):
        raise element.error(Problem.INVALID_VALUE)
    try:
        amount = parse_amount(element.value, element.attributes.get("Ccy", ""))
    except (InvalidAmount, InvalidCurrency):
        raise element.error(Problem.INVALID_VALUE) from None
    if direction == DEBIT:
        return Money(-amount.amount_minor, amount.currency)
    return amount


def _boolean(element: Element | None) -> bool:
    if element is None:
        return False
    if element.value not in BOOLEANS:
        raise element.error(Problem.INVALID_VALUE)
    return BOOLEANS[element.value]


def _optional_date(choice: Element | None) -> date | None:
    return None if choice is None else _date(choice)


def _date(choice: Element) -> date:
    """The calendar day as the bank states it, without time zone conversion."""
    element = choice.find("DtTm") or choice.require("Dt")
    return _calendar_day(element, DATE_PATTERNS[element.name])


def _calendar_day(element: Element, pattern: re.Pattern[str]) -> date:
    match = pattern.fullmatch(element.value)
    if match is None:
        raise element.error(Problem.INVALID_VALUE)
    try:
        return date.fromisoformat(match[1])
    except ValueError:
        raise element.error(Problem.INVALID_VALUE) from None


def _period(element: Element | None) -> Period | None:
    if element is None:
        return None
    start, end = (
        _calendar_day(element.require(name), DATE_PATTERNS["DtTm"])
        for name in ("FrDtTm", "ToDtTm")
    )
    if start > end:
        raise element.error(Problem.INVALID_VALUE)
    return Period(start, end)


def _reference(element: Element, placeholder: str, name: str) -> str | None:
    value = element.text(name)
    return None if value == placeholder else value


def _iban(account: Element | None) -> str | None:
    if account is None:
        return None
    value = account.text("Id", "IBAN")
    return None if value is None else "".join(value.split()).upper()


def _balances(report: Element) -> dict[str, Balance]:
    """The opening and closing balances by their code."""
    balances: dict[str, Balance] = {}
    for element in report.all("Bal"):
        code = element.require("Tp", "CdOrPrtry").text("Cd")
        if code not in OPENING_BALANCES + CLOSING_BALANCES:
            continue
        if code in balances:
            raise element.error(Problem.DUPLICATE_ELEMENT)
        amount = _signed_amount(element.require("Amt"), _direction(element))
        balances[code] = Balance(amount, _date(element.require("Dt")))
    return balances


def _preferred(balances: dict[str, Balance], codes: tuple[str, ...]) -> Balance | None:
    return next((balances[code] for code in codes if code in balances), None)
