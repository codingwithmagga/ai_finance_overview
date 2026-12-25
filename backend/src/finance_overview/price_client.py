"""Requests to EODHD for closing prices: bounded and read-only, no database.

Only the standard library is used. `http.client` never follows redirects and
ignores proxy settings. The service takes its key as a query parameter, so the
address of a request must never reach a log or an error message; errors carry a
code only.
"""

import http.client
import json
import ssl
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Annotated
from urllib.parse import quote, urlencode

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from finance_overview.config import (
    PRICES_HOST,
    PRICES_MAX_LISTING_LAG_DAYS,
    PRICES_MAX_LISTINGS,
    PRICES_MAX_RESPONSE_BYTES,
    PRICES_PREFERRED_EXCHANGES,
    PRICES_TIMEOUT_SECONDS,
)


class Problem(StrEnum):
    UNREACHABLE = "prices_unreachable"
    TIMEOUT = "prices_timeout"
    CERTIFICATE = "prices_certificate"
    REDIRECT = "prices_redirect"
    KEY_REJECTED = "prices_key_rejected"
    LIMIT_REACHED = "prices_limit_reached"
    UNEXPECTED_STATUS = "prices_unexpected_status"
    RESPONSE_TOO_LARGE = "prices_response_too_large"
    INVALID_RESPONSE = "prices_invalid_response"


class PriceServiceError(Exception):
    def __init__(self, problem: Problem) -> None:
        super().__init__(problem.value)
        self.problem = problem


@dataclass(frozen=True)
class Listing:
    """The last closing price of a security on one exchange."""

    exchange: str
    currency: str
    price: Decimal
    day: date
    primary: bool = False


class ListingFields(BaseModel):
    """One search result, as far as it is used. Gaps are normal."""

    exchange: Annotated[str, Field(alias="Exchange", pattern=r"^[A-Z0-9_-]{1,20}$")]
    kind: Annotated[str | None, Field(alias="Type", max_length=100)] = None
    currency: Annotated[str | None, Field(alias="Currency", max_length=20)] = None
    isin: Annotated[str | None, Field(alias="ISIN", max_length=20)] = None
    primary: Annotated[bool | None, Field(alias="isPrimary")] = None
    price: Annotated[
        Decimal | None,
        Field(alias="previousClose", lt=10**9, max_digits=30),
    ] = None
    day: Annotated[str | None, Field(alias="previousCloseDate", max_length=30)] = None


SearchResult = TypeAdapter(
    Annotated[list[ListingFields], Field(max_length=PRICES_MAX_LISTINGS)]
)


def connect() -> http.client.HTTPConnection:
    """Certificates and the host name are always verified."""
    return http.client.HTTPSConnection(
        PRICES_HOST,
        timeout=PRICES_TIMEOUT_SECONDS,
        context=ssl.create_default_context(),
    )


def fetch_listings(key: str, isin: str) -> list[Listing]:
    """The usable listings of a security; empty if the service has none."""
    query = urlencode({"api_token": key, "fmt": "json", "limit": PRICES_MAX_LISTINGS})
    body = _get(f"/api/search/{quote(isin, safe='')}?{query}")
    try:
        # Prices are read as exact decimals, never as floats.
        results = SearchResult.validate_python(json.loads(body, parse_float=Decimal))
    # Deeply nested arrays exhaust the recursion limit of the parser.
    except (ValidationError, ValueError, RecursionError) as error:
        raise PriceServiceError(Problem.INVALID_RESPONSE) from error
    return [
        listing
        for fields in results
        # The search also matches codes and names.
        if fields.isin == isin and (listing := _listing(fields)) is not None
    ]


def choose(listings: Iterable[Listing], currency: str) -> Listing | None:
    """The listing to take the price from, only in the wanted currency."""
    usable = [listing for listing in listings if listing.currency == currency]
    if not usable:
        return None
    newest = max(listing.day for listing in usable)
    lag = timedelta(days=PRICES_MAX_LISTING_LAG_DAYS)
    return min(
        (listing for listing in usable if newest - listing.day <= lag), key=_rank
    )


def _rank(listing: Listing) -> tuple[int, bool, str]:
    preferred = PRICES_PREFERRED_EXCHANGES
    place = (
        preferred.index(listing.exchange)
        if listing.exchange in preferred
        else len(preferred)
    )
    return place, not listing.primary, listing.exchange


def _listing(fields: ListingFields) -> Listing | None:
    # Bonds are quoted in percent of their nominal value, not per piece.
    if fields.kind is None or "bond" in fields.kind.lower():
        return None
    if fields.price is None or fields.price <= 0 or not fields.currency:
        return None
    try:
        day = date.fromisoformat(fields.day or "")
    except ValueError:
        return None
    return Listing(
        fields.exchange, fields.currency, fields.price, day, bool(fields.primary)
    )


def _get(path: str) -> bytes:
    connection = connect()
    try:
        connection.request(
            "GET",
            path,
            headers={"Accept": "application/json", "User-Agent": "finance-overview"},
        )
        response = connection.getresponse()
        _check_status(response.status)
        if response.headers.get_content_type() != "application/json":
            raise PriceServiceError(Problem.INVALID_RESPONSE)
        body = response.read(PRICES_MAX_RESPONSE_BYTES + 1)
        if len(body) > PRICES_MAX_RESPONSE_BYTES:
            raise PriceServiceError(Problem.RESPONSE_TOO_LARGE)
        return body
    except ssl.SSLCertVerificationError as error:
        raise PriceServiceError(Problem.CERTIFICATE) from error
    except TimeoutError as error:
        raise PriceServiceError(Problem.TIMEOUT) from error
    except http.client.HTTPException as error:
        raise PriceServiceError(Problem.INVALID_RESPONSE) from error
    except OSError as error:
        raise PriceServiceError(Problem.UNREACHABLE) from error
    finally:
        connection.close()


STATUS_PROBLEMS = {
    401: Problem.KEY_REJECTED,
    # The service answers so when the calls of the day are used up.
    402: Problem.LIMIT_REACHED,
    403: Problem.KEY_REJECTED,
    429: Problem.LIMIT_REACHED,
}


def _check_status(status: int) -> None:
    if status == 200:
        return
    if 300 <= status < 400:
        raise PriceServiceError(Problem.REDIRECT)
    raise PriceServiceError(STATUS_PROBLEMS.get(status, Problem.UNEXPECTED_STATUS))
