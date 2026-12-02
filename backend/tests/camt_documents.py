"""Small invented camt.052 files for the import tests."""

import io
import zipfile

NAMESPACE = "urn:iso:std:iso:20022:tech:xsd:camt.052.001.02"
OWN_IBAN = "DE00000000000000000001"


def document(*reports: str) -> bytes:
    return (
        f'<Document xmlns="{NAMESPACE}"><BkToCstmrAcctRpt>'
        f"{''.join(reports)}</BkToCstmrAcctRpt></Document>"
    ).encode()


def report(
    *entries: str,
    iban: str | None = OWN_IBAN,
    opening: str | None = None,
    closing: str | None = None,
    closing_currency: str = "EUR",
    period: tuple[int, int] | None = None,
) -> str:
    account = f"<Acct><Id><IBAN>{iban}</IBAN></Id></Acct>" if iban else ""
    balances = ""
    if opening:
        balances += _balance("OPBD", opening, "EUR")
    if closing:
        balances += _balance("CLBD", closing, closing_currency)
    stated = ""
    if period:
        start, end = (f"2026-01-{day:02d}T00:00:00" for day in period)
        stated = f"<FrToDt><FrDtTm>{start}</FrDtTm><ToDtTm>{end}</ToDtTm></FrToDt>"
    return f"<Rpt>{stated}{account}{balances}{''.join(entries)}</Rpt>"


def entry(
    amount: str,
    direction: str = "DBIT",
    *,
    day: int = 5,
    name: str = "Invented Shop",
    purpose: str = "Kartenzahlung",
    reference: str | None = None,
    currency: str = "EUR",
    pending: bool = False,
    reversal: bool = False,
    counterparty_iban: str | None = None,
) -> str:
    status = "PDNG" if pending else "BOOK"
    date = f"<Dt>2026-01-{day:02d}</Dt>"
    dates = f"<ValDt>{date}</ValDt>" if pending else f"<BookgDt>{date}</BookgDt>"
    bank = f"<AcctSvcrRef>{reference}</AcctSvcrRef>" if reference else ""
    reversed_ = "<RvslInd>true</RvslInd>" if reversal else ""
    role = "Cdtr" if (direction == "DBIT") != reversal else "Dbtr"
    account = (
        f"<{role}Acct><Id><IBAN>{counterparty_iban}</IBAN></Id></{role}Acct>"
        if counterparty_iban
        else ""
    )
    return (
        f'<Ntry><Amt Ccy="{currency}">{amount}</Amt>'
        f"<CdtDbtInd>{direction}</CdtDbtInd>{reversed_}<Sts>{status}</Sts>"
        f"{dates}{bank}<NtryDtls><TxDtls>"
        f"<RltdPties><{role}><Nm>{name}</Nm></{role}>{account}</RltdPties>"
        f"<RmtInf><Ustrd>{purpose}</Ustrd></RmtInf>"
        "</TxDtls></NtryDtls></Ntry>"
    )


def archive(*files: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
        for number, content in enumerate(files):
            target.writestr(f"invented-{number}.xml", content)
    return buffer.getvalue()


def _balance(code: str, amount: str, currency: str) -> str:
    return (
        f"<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry></Tp>"
        f'<Amt Ccy="{currency}">{amount}</Amt><CdtDbtInd>CRDT</CdtDbtInd>'
        "<Dt><Dt>2026-01-05</Dt></Dt></Bal>"
    )
