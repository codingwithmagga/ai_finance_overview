"""The ISIN of a security whose export names it by its WKN only.

A WKN does not tell the ISIN: the two are related for German securities alone. So
nothing is derived, and the user enters it once per security. It belongs to the
security, not to an account or import, and so survives later imports.
"""

import re
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.orm import Session

from finance_overview.accounts import DatabaseSession
from finance_overview.storage.models import (
    SecurityIsin,
    Transaction,
    current_transactions,
)

ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")
WKN = re.compile(r"[A-Z0-9]{6}")
# Room for the spaces that some documents write between the parts of an ISIN.
MAX_INPUT_LENGTH = 30


class IsinChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: Annotated[str, StringConstraints(max_length=20)]
    # null removes it.
    isin: Annotated[str, StringConstraints(max_length=MAX_INPUT_LENGTH)] | None


class IsinView(BaseModel):
    symbol: str
    isin: str | None


router = APIRouter(prefix="/securities/isin")


@router.put("")
def set_isin(data: IsinChange, session: DatabaseSession) -> IsinView:
    if not takes_isin(data.symbol):
        raise HTTPException(409, "isin_not_allowed")
    known = sa.select(Transaction.id).where(
        Transaction.symbol == data.symbol, current_transactions()
    )
    if session.scalar(known.limit(1)) is None:
        raise HTTPException(404, "security_not_found")
    isin = None
    if data.isin is None:
        session.execute(
            sa.delete(SecurityIsin).where(SecurityIsin.symbol == data.symbol)
        )
    else:
        isin = "".join(data.isin.split()).upper()
        if not is_valid_isin(isin):
            raise HTTPException(422, "invalid_isin")
        session.merge(SecurityIsin(symbol=data.symbol, isin=isin))
    session.commit()
    return IsinView(symbol=data.symbol, isin=isin)


def takes_isin(symbol: str) -> bool:
    """Whether the symbol is a WKN; an ISIN or a ticker needs nothing entered."""
    return WKN.fullmatch(symbol) is not None


def is_valid_isin(text: str) -> bool:
    """The form and the check digit (ISO 6166), which catches most typing errors."""
    if ISIN.fullmatch(text) is None:
        return False
    # Letters count as two digits, from A = 10 to Z = 35.
    digits = "".join(str(int(character, 36)) for character in text)
    total = 0
    for position, digit in enumerate(reversed(digits)):
        value = int(digit) * (2 if position % 2 else 1)
        total += value // 10 + value % 10
    return total % 10 == 0


def entered_isins(session: Session) -> dict[str, str]:
    """What the user entered, per symbol."""
    return {row.symbol: row.isin for row in session.scalars(sa.select(SecurityIsin))}
