import io
import zipfile
from datetime import date
from pathlib import Path

import pytest

from finance_overview.config import ImportLimits
from finance_overview.money import Money
from finance_overview.parsers.camt052 import parse_camt052
from finance_overview.statements import (
    Balance,
    NoticeCode,
    ParsedTransaction,
    Period,
    Problem,
    StatementFileError,
    TransactionStatus,
)

FIXTURES = Path(__file__).parent / "fixtures" / "camt052"
VERSIONS = ("001.02", "001.08")
NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:camt.052."
OWN_IBAN = "DE00000000000000000001"
# Stands for private content: no error may repeat it.
PRIVATE_TEXT = "Geheimnis4711"


def fixture(version: str) -> bytes:
    return (FIXTURES / f"invented-{version.replace('.', '-')}.xml").read_bytes()


def document(report: str, version: str = "001.02") -> bytes:
    return (
        f'<Document xmlns="{NAMESPACE}{version}"><BkToCstmrAcctRpt>'
        f"<Rpt>{report}</Rpt></BkToCstmrAcctRpt></Document>"
    ).encode()


def entry(
    amount: str = "1.00",
    direction: str = "DBIT",
    *,
    currency: str = "EUR",
    status: str = "<Sts>BOOK</Sts>",
    dates: str = "<BookgDt><Dt>2026-01-05</Dt></BookgDt>",
    extra: str = "",
) -> str:
    return (
        f'<Ntry><Amt Ccy="{currency}">{amount}</Amt>'
        f"<CdtDbtInd>{direction}</CdtDbtInd>{status}{dates}{extra}</Ntry>"
    )


def detail(amount: str | None, body: str = "") -> str:
    stated = (
        f'<AmtDtls><TxAmt><Amt Ccy="EUR">{amount}</Amt></TxAmt></AmtDtls>'
        if amount
        else ""
    )
    return f"<TxDtls>{stated}{body}</TxDtls>"


def batch(*details: str, count: int | None = None) -> str:
    stated = f"<Btch><NbOfTxs>{count}</NbOfTxs></Btch>" if count else ""
    return f"<NtryDtls>{stated}{''.join(details)}</NtryDtls>"


def transactions(data: bytes) -> list[ParsedTransaction]:
    return [t for s in parse_camt052(data).statements for t in s.transactions]


def only_transaction(report: str, version: str = "001.02") -> ParsedTransaction:
    (transaction,) = transactions(document(report, version))
    return transaction


def failure(data: bytes, limits: ImportLimits | None = None) -> StatementFileError:
    with pytest.raises(StatementFileError) as caught:
        parse_camt052(data, limits or ImportLimits())
    return caught.value


def archive(
    *members: tuple[str, bytes], compression: int = zipfile.ZIP_DEFLATED
) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as target:
        for name, content in members:
            target.writestr(name, content)
    return buffer.getvalue()


# --- Report period ----------------------------------------------------------


def period(start: str, end: str) -> str:
    return f"<FrToDt><FrDtTm>{start}</FrDtTm><ToDtTm>{end}</ToDtTm></FrToDt>"


def test_stated_report_period_is_read_without_time_zone_conversion() -> None:
    stated = period("2026-01-01T00:00:00+01:00", "2026-01-31T23:59:59.999+01:00")

    (statement,) = parse_camt052(document(stated + entry())).statements

    assert statement.period == Period(date(2026, 1, 1), date(2026, 1, 31))


def test_report_without_a_period_has_none() -> None:
    (statement,) = parse_camt052(document(entry())).statements

    assert statement.period is None


@pytest.mark.parametrize(
    ("stated", "problem"),
    [
        (period("2026-01-31T00:00:00", "2026-01-01T00:00:00"), Problem.INVALID_VALUE),
        (period(PRIVATE_TEXT, "2026-01-01T00:00:00"), Problem.INVALID_VALUE),
        (
            period("2026-02-30T00:00:00", "2026-03-01T00:00:00"),
            Problem.INVALID_VALUE,
        ),
        (
            "<FrToDt><FrDtTm>2026-01-01T00:00:00</FrDtTm></FrToDt>",
            Problem.MISSING_ELEMENT,
        ),
    ],
)
def test_unusable_report_period_fails_the_file(stated: str, problem: Problem) -> None:
    error = failure(document(stated + entry()))

    assert error.problem is problem
    assert PRIVATE_TEXT not in str(error)


# --- Both message versions -------------------------------------------------


def test_both_versions_give_the_same_result() -> None:
    assert parse_camt052(fixture("001.02")) == parse_camt052(fixture("001.08"))


@pytest.mark.parametrize("version", VERSIONS)
def test_statement_is_read_completely(version: str) -> None:
    result = parse_camt052(fixture(version))

    (statement,) = result.statements
    assert result.notices == ()
    assert statement.account_iban == OWN_IBAN
    assert statement.opening_balance == Balance(Money(100000, "EUR"), date(2026, 1, 4))
    assert statement.closing_balance == Balance(Money(100250, "EUR"), date(2026, 1, 12))
    assert statement.transactions[0] == ParsedTransaction(
        position=0,
        status=TransactionStatus.BOOKED,
        amount=Money(-4250, "EUR"),
        reversal=False,
        booking_date=date(2026, 1, 5),
        value_date=date(2026, 1, 5),
        counterparty_name="Stadtwerke Müsterlingen",
        counterparty_iban="DE00000000000000000002",
        purpose="Abschlag Strom Januar\nZähler für Größenwahn 4",
        end_to_end_reference="E2E-INVENTED-1",
        mandate_reference="MANDATE-1",
        creditor_id="DE00ZZZ00000000001",
        bank_reference="REF-0001",
    )
    assert [t.position for t in statement.transactions] == [0, 1, 2, 3, 4]
    assert [t.amount.amount_minor for t in statement.transactions] == [
        -4250,
        1500,
        1000,
        2000,
        -999,
    ]


@pytest.mark.parametrize("version", VERSIONS)
def test_booked_and_pending_entries_are_distinguished(version: str) -> None:
    *booked, pending = transactions(fixture(version))

    assert {t.status for t in booked} == {TransactionStatus.BOOKED}
    assert pending.status is TransactionStatus.PENDING
    assert pending.booking_date is None
    assert pending.value_date == date(2026, 1, 12)
    assert pending.bank_reference is None
    assert pending.counterparty_name is None
    assert pending.counterparty_iban is None


@pytest.mark.parametrize("version", VERSIONS)
def test_returned_debit_comes_back_from_the_original_creditor(version: str) -> None:
    returned = transactions(fixture(version))[1]

    assert returned.reversal
    assert returned.amount == Money(1500, "EUR")
    assert returned.counterparty_name == "Turnverein Phantasia"
    assert returned.counterparty_iban == "DE00000000000000000003"
    assert returned.creditor_id == "DE00ZZZ00000000002"


@pytest.mark.parametrize("version", VERSIONS)
def test_batch_is_split_into_its_details(version: str) -> None:
    first, second = transactions(fixture(version))[2:4]

    assert (first.counterparty_name, second.counterparty_name) == (
        "Max Mustermann",
        "Jörg Überall",
    )
    assert (first.purpose, second.purpose) == ("Sammelposten 1", "Sammelposten 2")
    # The reference of the entry is shared, so it cannot identify a part.
    assert (first.bank_reference, second.bank_reference) == (
        "REF-PART-1",
        "REF-PART-2",
    )
    assert first.booking_date == second.booking_date == date(2026, 1, 9)
    assert first.end_to_end_reference is None


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("PART-1", "PART-2", ("PART-1", "PART-2")),
        ("SAME", "SAME", (None, None)),
        ("WHOLE", "PART-2", (None, "PART-2")),
    ],
    ids=["own", "shared by parts", "that of the entry"],
)
def test_a_part_keeps_only_a_reference_of_its_own(
    first: str, second: str, expected: tuple[str | None, str | None]
) -> None:
    details = [
        detail("1.00", f"<Refs><AcctSvcrRef>{reference}</AcctSvcrRef></Refs>")
        for reference in (first, second)
    ]
    extra = "<AcctSvcrRef>WHOLE</AcctSvcrRef>" + batch(*details)

    parts = transactions(document(entry("2.00", extra=extra)))

    assert tuple(part.bank_reference for part in parts) == expected


# --- Signs and reversals ---------------------------------------------------


@pytest.mark.parametrize(
    ("direction", "indicator", "minor", "reversal"),
    [
        ("DBIT", "", -100, False),
        ("CRDT", "", 100, False),
        ("CRDT", "<RvslInd>false</RvslInd>", 100, False),
        # The direction already describes the reversal itself.
        ("CRDT", "<RvslInd>true</RvslInd>", 100, True),
        ("DBIT", "<RvslInd>1</RvslInd>", -100, True),
    ],
)
def test_sign_follows_the_direction_of_the_entry(
    direction: str, indicator: str, minor: int, reversal: bool
) -> None:
    # RvslInd precedes the status in the schema.
    transaction = only_transaction(
        entry(direction=direction, status=f"{indicator}<Sts>BOOK</Sts>")
    )

    assert transaction.amount.amount_minor == minor
    assert transaction.reversal is reversal


PARTIES = (
    "<RltdPties><Dbtr><Nm>Zahler</Nm></Dbtr><Cdtr><Nm>Empfänger</Nm></Cdtr></RltdPties>"
)


@pytest.mark.parametrize(
    ("direction", "indicator", "counterparty"),
    [
        ("DBIT", "", "Empfänger"),
        ("CRDT", "", "Zahler"),
        ("CRDT", "<RvslInd>true</RvslInd>", "Empfänger"),
        ("DBIT", "<RvslInd>true</RvslInd>", "Zahler"),
    ],
)
def test_counterparty_without_account_numbers(
    direction: str, indicator: str, counterparty: str
) -> None:
    transaction = only_transaction(
        entry(
            direction=direction,
            status=f"{indicator}<Sts>BOOK</Sts>",
            extra=batch(detail(None, PARTIES)),
        )
    )

    assert transaction.counterparty_name == counterparty


@pytest.mark.parametrize(("own", "counterparty"), [("Dbtr", "E"), ("Cdtr", "Z")])
def test_own_account_number_decides_the_counterparty(
    own: str, counterparty: str
) -> None:
    # A reversal whose bank swapped the parties: the direction would mislead.
    parties = (
        "<RltdPties><Dbtr><Nm>Z</Nm></Dbtr><Cdtr><Nm>E</Nm></Cdtr>"
        f"<{own}Acct><Id><IBAN>{OWN_IBAN}</IBAN></Id></{own}Acct></RltdPties>"
    )
    report = f"<Acct><Id><IBAN>{OWN_IBAN}</IBAN></Id></Acct>" + entry(
        direction="CRDT" if own == "Dbtr" else "DBIT",
        extra=batch(detail(None, parties)),
    )

    assert only_transaction(report).counterparty_name == counterparty


@pytest.mark.parametrize(
    ("identifications", "creditor_id"),
    [
        ("<Othr><Id>A</Id></Othr>", "A"),
        (
            "<Othr><Id>A</Id></Othr>"
            "<Othr><Id>B</Id><SchmeNm><Prtry>SEPA</Prtry></SchmeNm></Othr>",
            "B",
        ),
        ("<Othr><Id>A</Id><SchmeNm><Prtry>OTHER</Prtry></SchmeNm></Othr>", None),
        ("<Othr><Id>A</Id></Othr><Othr><Id>B</Id></Othr>", None),
    ],
)
def test_only_an_unambiguous_creditor_id_is_read(
    identifications: str, creditor_id: str | None
) -> None:
    parties = (
        f"<RltdPties><Cdtr><Id><PrvtId>{identifications}</PrvtId></Id></Cdtr>"
        "</RltdPties>"
    )

    transaction = only_transaction(entry(extra=batch(detail(None, parties))))

    assert transaction.creditor_id == creditor_id


# --- Optional content ------------------------------------------------------


def test_missing_details_are_none() -> None:
    result = parse_camt052(document(entry()))

    (statement,) = result.statements
    assert statement.account_iban is None
    assert statement.opening_balance is None
    assert statement.closing_balance is None
    assert statement.transactions == (
        ParsedTransaction(
            position=0,
            status=TransactionStatus.BOOKED,
            amount=Money(-100, "EUR"),
            reversal=False,
            booking_date=date(2026, 1, 5),
        ),
    )


def test_placeholders_and_empty_texts_are_none() -> None:
    body = (
        "<Refs><EndToEndId>NOTPROVIDED</EndToEndId><MndtId> </MndtId></Refs>"
        "<RltdPties><Cdtr><Nm/></Cdtr></RltdPties>"
        "<RmtInf><Ustrd>  </Ustrd></RmtInf>"
    )
    transaction = only_transaction(
        entry(extra="<AcctSvcrRef>NONREF</AcctSvcrRef>" + batch(detail(None, body)))
    )

    assert transaction == ParsedTransaction(
        position=0,
        status=TransactionStatus.BOOKED,
        amount=Money(-100, "EUR"),
        reversal=False,
        booking_date=date(2026, 1, 5),
    )


def test_account_numbers_are_normalized() -> None:
    report = "<Acct><Id><IBAN> de00 0000 0000 0000 0000 01 </IBAN></Id></Acct>"

    (statement,) = parse_camt052(document(report)).statements

    assert statement.account_iban == OWN_IBAN


def balance(code: str, amount: str, direction: str = "CRDT") -> str:
    return (
        f"<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp>"
        f'<Amt Ccy="EUR">{amount}</Amt><CdtDbtInd>{direction}</CdtDbtInd>'
        "<Dt><DtTm>2026-01-05T23:59:59+01:00</DtTm></Dt></Bal>"
    )


def test_balances_have_a_sign_and_opening_is_preferred() -> None:
    report = (
        balance("PRCD", "1.00")
        + balance("OPBD", "2.00", "DBIT")
        # Other kinds, such as available or interim balances, are ignored.
        + balance("ITBD", "3.00")
        + balance("CLAV", "4.00")
    )

    (statement,) = parse_camt052(document(report)).statements

    assert statement.opening_balance == Balance(Money(-200, "EUR"), date(2026, 1, 5))
    assert statement.closing_balance is None


def test_dates_are_not_moved_between_time_zones() -> None:
    transaction = only_transaction(
        entry(
            dates="<BookgDt><DtTm>2026-01-05T00:30:00+14:00</DtTm></BookgDt>"
            "<ValDt><Dt>2026-01-06-12:00</Dt></ValDt>"
        )
    )

    assert transaction.booking_date == date(2026, 1, 5)
    assert transaction.value_date == date(2026, 1, 6)


def test_several_reports_are_numbered_through() -> None:
    data = document(entry() + "</Rpt><Rpt>" + entry())

    result = parse_camt052(data)

    assert [[t.position for t in s.transactions] for s in result.statements] == [
        [0],
        [1],
    ]


def test_identical_entries_both_survive() -> None:
    assert len(transactions(document(entry() + entry()))) == 2


@pytest.mark.parametrize("encoding", ["ISO-8859-1", "ISO-8859-15", "windows-1252"])
def test_umlauts_in_other_encodings(encoding: str) -> None:
    body = "<RmtInf><Ustrd>Überweisung für Büroöfen, groß</Ustrd></RmtInf>"
    text = document(entry(extra=batch(detail(None, body)))).decode()
    data = f'<?xml version="1.0" encoding="{encoding}"?>{text}'.encode(encoding)

    assert transactions(data)[0].purpose == "Überweisung für Büroöfen, groß"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_byte_order_marks_are_accepted(encoding: str) -> None:
    data = document(entry()).decode().encode(encoding)

    assert len(transactions(data)) == 1


def test_supplementary_data_is_ignored() -> None:
    extra = (
        '<SplmtryData><Envlp><Any xmlns="urn:example:bank"><Ntry/></Any>'
        "</Envlp></SplmtryData>"
    )

    assert len(transactions(document(entry() + extra))) == 1


# --- Batches that cannot be split ------------------------------------------

SHARED = "<RmtInf><Ustrd>Gemeinsam</Ustrd></RmtInf>"


def name(text: str) -> str:
    return f"<RltdPties><Cdtr><Nm>{text}</Nm></Cdtr></RltdPties>"


@pytest.mark.parametrize(
    "details",
    [
        # The amounts do not add up.
        batch(detail("1.00", name("A") + SHARED), detail("1.00", name("B") + SHARED)),
        # An amount is missing.
        batch(detail("3.00", name("A") + SHARED), detail(None, name("B") + SHARED)),
        # Another currency cannot be added up.
        batch(
            detail("1.00", name("A") + SHARED),
            detail("2.00", name("B") + SHARED).replace('"EUR"', '"USD"'),
        ),
        # One detail points the other way, so the signed sum differs.
        batch(
            detail("1.00", name("A") + SHARED),
            detail(None, name("B") + SHARED).replace(
                "<TxDtls>",
                '<TxDtls><Amt Ccy="EUR">2.00</Amt><CdtDbtInd>CRDT</CdtDbtInd>',
            ),
        ),
    ],
    ids=["wrong sum", "no amount", "currency", "direction"],
)
def test_unsplittable_batch_is_kept_whole_and_reported(details: str) -> None:
    result = parse_camt052(
        document(
            entry() + entry("3.00", extra="<AcctSvcrRef>WHOLE</AcctSvcrRef>" + details)
        )
    )

    whole = result.statements[0].transactions[1]
    assert len(result.statements[0].transactions) == 2
    assert whole.amount == Money(-300, "EUR")
    assert whole.bank_reference == "WHOLE"
    # Only what all details agree on describes the whole entry.
    assert whole.purpose == "Gemeinsam"
    assert whole.counterparty_name is None
    (notice,) = result.notices
    assert notice.code is NoticeCode.BATCH_NOT_SPLIT
    assert notice.position == 1
    assert notice.location.entry == 2


@pytest.mark.parametrize(
    "details",
    [batch(count=12), batch(detail("1.00", name("A") + SHARED), count=2)],
    ids=["no details", "one of two"],
)
def test_batch_with_missing_details_is_kept_whole(details: str) -> None:
    result = parse_camt052(document(entry(extra=details)))

    (whole,) = result.statements[0].transactions
    # One detail must not describe the others.
    assert (whole.counterparty_name, whole.purpose) == (None, None)
    assert [n.code for n in result.notices] == [NoticeCode.BATCH_NOT_SPLIT]


def test_details_of_several_blocks_are_split_together() -> None:
    extra = batch(detail("1.00")) + batch(detail("2.00"))

    result = parse_camt052(document(entry("3.00", extra=extra)))

    assert [t.amount.amount_minor for t in result.statements[0].transactions] == [
        -100,
        -200,
    ]
    assert result.notices == ()


def test_single_detail_in_foreign_currency_keeps_the_booked_amount() -> None:
    body = detail("5.00").replace('"EUR"', '"USD"')

    result = parse_camt052(document(entry("4.20", extra=batch(body))))

    assert result.statements[0].transactions[0].amount == Money(-420, "EUR")
    assert result.notices == ()


# --- Unsupported and damaged content ----------------------------------------


@pytest.mark.parametrize(
    ("report", "problem", "element"),
    [
        (
            "<Ntry><CdtDbtInd>DBIT</CdtDbtInd><Sts>BOOK</Sts></Ntry>",
            Problem.MISSING_ELEMENT,
            "Amt",
        ),
        (entry(direction=PRIVATE_TEXT), Problem.INVALID_VALUE, "CdtDbtInd"),
        (entry(PRIVATE_TEXT), Problem.INVALID_VALUE, "Amt"),
        (entry("-1.00"), Problem.INVALID_VALUE, "Amt"),
        (entry("1.001"), Problem.INVALID_VALUE, "Amt"),
        (entry(currency="XXX"), Problem.INVALID_VALUE, "Amt"),
        (entry().replace(' Ccy="EUR"', ""), Problem.INVALID_VALUE, "Amt"),
        (entry(status=""), Problem.MISSING_ELEMENT, "Sts"),
        (entry(status="<Sts>INFO</Sts>"), Problem.UNSUPPORTED_STATUS, "Sts"),
        (entry(status=f"<Sts>{PRIVATE_TEXT}</Sts>"), Problem.UNSUPPORTED_STATUS, "Sts"),
        (entry(dates=""), Problem.MISSING_ELEMENT, "BookgDt"),
        (entry(dates="<BookgDt/>"), Problem.MISSING_ELEMENT, "Dt"),
        (
            entry(dates="<BookgDt><Dt>2026-02-30</Dt></BookgDt>"),
            Problem.INVALID_VALUE,
            "Dt",
        ),
        (
            entry(dates="<BookgDt><Dt>20260105</Dt></BookgDt>"),
            Problem.INVALID_VALUE,
            "Dt",
        ),
        (
            entry(status="<RvslInd>yes</RvslInd><Sts>BOOK</Sts>"),
            Problem.INVALID_VALUE,
            "RvslInd",
        ),
        (
            entry(extra='<Amt Ccy="EUR">2.00</Amt>'),
            Problem.DUPLICATE_ELEMENT,
            "Amt",
        ),
        (
            entry(extra=batch("<Btch><NbOfTxs>x</NbOfTxs></Btch>")),
            Problem.INVALID_VALUE,
            "NbOfTxs",
        ),
        (
            balance("CLBD", "1.00") + balance("CLBD", "2.00"),
            Problem.DUPLICATE_ELEMENT,
            "Bal",
        ),
    ],
)
def test_unreadable_content_fails_with_its_location(
    report: str, problem: Problem, element: str
) -> None:
    error = failure(document(report))

    assert error.problem is problem
    assert error.location.line == 1
    assert error.location.element is not None
    assert error.location.element.split("/")[-1] == element
    assert PRIVATE_TEXT not in str(error)


def test_error_names_line_and_entry() -> None:
    data = document("\n" + entry() + "\n" + entry(f"\n{PRIVATE_TEXT}"))

    error = failure(data)

    assert error.location.file is None
    assert error.location.line == 3
    assert error.location.entry == 2
    assert error.location.element == "Document/BkToCstmrAcctRpt/Rpt/Ntry/Amt"
    assert "line 3" in str(error)
    assert "entry 2" in str(error)


@pytest.mark.parametrize(
    "report",
    [
        # An entry where the schema does not have one must not vanish.
        "<Acct>" + entry() + "</Acct>",
        entry().replace("<Ntry>", '<Ntry xmlns="urn:example:other">'),
    ],
)
def test_no_entry_is_skipped_silently(report: str) -> None:
    error = failure(document(report))

    assert error.problem is Problem.UNEXPECTED_ELEMENT
    assert error.location.line == 1


def test_names_from_the_file_do_not_reach_the_location() -> None:
    data = document(f"<{PRIVATE_TEXT}>{entry()}</{PRIVATE_TEXT}>")

    assert PRIVATE_TEXT not in str(failure(data))


@pytest.mark.parametrize(
    ("data", "problem"),
    [
        (b"", Problem.NOT_WELL_FORMED),
        (b"Buchungstag;Betrag", Problem.NOT_WELL_FORMED),
        (b"\x00\x01\x02", Problem.NOT_WELL_FORMED),
        (document(entry(PRIVATE_TEXT))[:-30], Problem.NOT_WELL_FORMED),
        (document(f"<{PRIVATE_TEXT}></x>"), Problem.NOT_WELL_FORMED),
        (b'<?xml version="1.0" encoding="no-such"?><a/>', Problem.NOT_WELL_FORMED),
        (b'<?xml version="1.0" encoding="shift_jis"?><a/>', Problem.NOT_WELL_FORMED),
        (b"<html/>", Problem.UNSUPPORTED_FORMAT),
        (f"<{PRIVATE_TEXT}/>".encode(), Problem.UNSUPPORTED_FORMAT),
        (b"<Document/>", Problem.UNSUPPORTED_FORMAT),
        (document(entry(), "001.06"), Problem.UNSUPPORTED_FORMAT),
        # A day statement (camt.053) is not an account report.
        (
            document(entry()).replace(b"camt.052", b"camt.053"),
            Problem.UNSUPPORTED_FORMAT,
        ),
        (
            f'<Document xmlns="{NAMESPACE}001.02"/>'.encode(),
            Problem.MISSING_ELEMENT,
        ),
        (
            f'<Document xmlns="{NAMESPACE}001.02"><BkToCstmrAcctRpt/>'
            "</Document>".encode(),
            Problem.MISSING_ELEMENT,
        ),
    ],
)
def test_unsupported_and_damaged_files(data: bytes, problem: Problem) -> None:
    error = failure(data)

    assert error.problem is problem
    assert PRIVATE_TEXT not in str(error)
    # Nothing that quotes the file may travel along in a traceback.
    assert error.__cause__ is None
    assert error.__suppress_context__ or error.__context__ is None


# --- Entity attacks ---------------------------------------------------------


def with_doctype(declarations: str, text: str) -> bytes:
    return (
        f"<!DOCTYPE Document [{declarations}]>"
        + document(entry(extra=f"<AcctSvcrRef>{text}</AcctSvcrRef>")).decode()
    ).encode()


def test_external_entities_are_refused(tmp_path: Path) -> None:
    private = tmp_path / "private.txt"
    private.write_text(PRIVATE_TEXT)
    data = with_doctype(f'<!ENTITY x SYSTEM "{private.as_uri()}">', "&x;")

    error = failure(data)

    assert error.problem is Problem.DTD_NOT_ALLOWED
    assert PRIVATE_TEXT not in str(error)


@pytest.mark.parametrize(
    "data",
    [
        with_doctype(
            '<!ENTITY a "aaaaaaaaaa">'
            + "".join(
                f'<!ENTITY {new} "{f"&{old};" * 10}">'
                for old, new in zip("abcdefgh", "bcdefghi", strict=True)
            ),
            "&i;",
        ),
        with_doctype('<!ENTITY % p SYSTEM "http://example.invalid/x.dtd"> %p;', "a"),
        b'<!DOCTYPE Document SYSTEM "http://example.invalid/x.dtd"><Document/>',
        b"<!DOCTYPE Document><Document/>",
    ],
    ids=["billion laughs", "parameter entity", "external dtd", "empty dtd"],
)
def test_document_type_definitions_are_refused(data: bytes) -> None:
    assert failure(data).problem is Problem.DTD_NOT_ALLOWED


def test_undeclared_entities_are_refused() -> None:
    data = document(entry(extra="<AcctSvcrRef>&x;</AcctSvcrRef>"))

    assert failure(data).problem is Problem.NOT_WELL_FORMED


# --- Size limits ------------------------------------------------------------


@pytest.mark.parametrize(
    ("limits", "problem"),
    [
        (ImportLimits(max_file_bytes=100), Problem.FILE_TOO_LARGE),
        (ImportLimits(max_elements=5), Problem.TOO_COMPLEX),
        (ImportLimits(max_depth=3), Problem.TOO_COMPLEX),
    ],
)
def test_size_of_a_file_is_limited(limits: ImportLimits, problem: Problem) -> None:
    assert failure(document(entry()), limits).problem is problem


def test_deeply_nested_files_are_refused() -> None:
    data = document("<a>" * 100_000 + "</a>" * 100_000)

    assert failure(data).problem is Problem.TOO_COMPLEX


# --- Archives ---------------------------------------------------------------


@pytest.mark.parametrize("compression", [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def test_archive_with_several_files(compression: int) -> None:
    data = archive(
        ("a.xml", fixture("001.02")),
        ("folder/", b""),
        ("folder/B.XML", fixture("001.08")),
        compression=compression,
    )

    result = parse_camt052(data)

    first, second = result.statements
    assert [t.position for t in first.transactions + second.transactions] == list(
        range(10)
    )
    assert first.opening_balance == second.opening_balance


def test_errors_in_an_archive_name_the_file_by_number() -> None:
    data = archive(("a.xml", fixture("001.02")), (f"{PRIVATE_TEXT}.xml", b"<a"))

    error = failure(data)

    assert error.location.file == 2
    assert error.location.line == 1
    assert "file 2" in str(error)
    assert PRIVATE_TEXT not in str(error)


def test_notices_in_an_archive_name_the_file() -> None:
    data = archive(
        ("a.xml", fixture("001.02")),
        ("b.xml", document(entry(extra=batch(count=3)))),
    )

    (notice,) = parse_camt052(data).notices

    assert (notice.location.file, notice.location.entry, notice.position) == (2, 1, 5)


@pytest.mark.parametrize(
    "data",
    [archive(), archive(("folder/", b""))],
    ids=["empty", "only a folder"],
)
def test_archive_without_files(data: bytes) -> None:
    assert failure(data).problem is Problem.EMPTY_ARCHIVE


@pytest.mark.parametrize("member", ["notes.txt", "inner.zip"])
def test_other_files_in_an_archive_are_not_skipped(member: str) -> None:
    data = archive(("a.xml", fixture("001.02")), (member, b"invented"))

    error = failure(data)

    assert error.problem is Problem.UNSUPPORTED_ARCHIVE
    assert error.location.file == 2


def test_unusual_compression_is_refused() -> None:
    data = archive(("a.xml", b"<a/>"), compression=zipfile.ZIP_LZMA)

    assert failure(data).problem is Problem.UNSUPPORTED_ARCHIVE


def patched(data: bytes, signature: bytes, offset: int, value: bytes) -> bytes:
    start = data.index(signature) + offset
    return data[:start] + value + data[start + len(value) :]


LOCAL_HEADER = b"PK\x03\x04"
CENTRAL_HEADER = b"PK\x01\x02"


def test_encrypted_archive_is_refused() -> None:
    data = archive(("a.xml", b"<a/>"))
    data = patched(data, CENTRAL_HEADER, 8, b"\x01\x00")

    assert failure(data).problem is Problem.ENCRYPTED_ARCHIVE


@pytest.mark.parametrize(
    "damage",
    [
        lambda data: data[: len(data) // 2],
        lambda data: data[:40] + b"\xff" * 20 + data[60:],
        lambda data: patched(data, CENTRAL_HEADER, 16, b"\0\0\0\0"),
        lambda data: patched(data, LOCAL_HEADER, 2, b"XX"),
        lambda data: patched(data, CENTRAL_HEADER, 42, b"\xff\xff\xff\x7f"),
    ],
    ids=["truncated", "content", "checksum", "local header", "offset"],
)
def test_damaged_archive(damage) -> None:
    data = damage(archive(("a.xml", fixture("001.02"))))

    error = failure(data)

    assert error.problem is Problem.DAMAGED_ARCHIVE
    assert error.__cause__ is None


def test_archive_size_is_limited() -> None:
    data = archive(("a.xml", fixture("001.02")))

    error = failure(data, ImportLimits(max_archive_bytes=100))

    assert error.problem is Problem.ARCHIVE_TOO_LARGE


def test_number_of_archive_members_is_limited() -> None:
    data = archive(("a.xml", b"<a/>"), ("b.xml", b"<a/>"), ("c.xml", b"<a/>"))

    error = failure(data, ImportLimits(max_archive_members=2))

    assert error.problem is Problem.TOO_MANY_FILES


def test_archive_bomb_is_refused_before_it_is_unpacked() -> None:
    # A few kilobytes that unpack to more than the limit for one file.
    data = archive(("bomb.xml", b" " * (ImportLimits().max_file_bytes + 1)))
    assert len(data) < 100_000

    error = failure(data)

    assert error.problem is Problem.FILE_TOO_LARGE
    assert error.location.file == 1


def test_total_unpacked_size_is_limited() -> None:
    content = fixture("001.02")
    data = archive(("a.xml", content), ("b.xml", content))

    error = failure(data, ImportLimits(max_unpacked_bytes=len(content) + 1))

    assert error.problem is Problem.ARCHIVE_TOO_LARGE


def test_understated_size_does_not_get_around_the_limit() -> None:
    data = archive(("bomb.xml", b" " * 100_000))
    # The directory claims ten bytes for the member.
    data = patched(data, CENTRAL_HEADER, 24, (10).to_bytes(4, "little"))

    error = failure(data, ImportLimits(max_file_bytes=1000))

    assert error.problem is Problem.DAMAGED_ARCHIVE


def test_nothing_is_written_to_disk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    before = sorted(tmp_path.rglob("*"))

    parse_camt052(archive(("../escape.xml", fixture("001.02"))))

    assert sorted(tmp_path.rglob("*")) == before
    assert not (tmp_path.parent / "escape.xml").exists()
