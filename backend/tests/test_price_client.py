import http.client
import json
import ssl
from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pytest
from broker_documents import ISIN_A, ISIN_B
from fake_prices import KEY, Answer, FakePrices, day, listing, running

from finance_overview import price_client
from finance_overview.config import PRICES_MAX_RESPONSE_BYTES
from finance_overview.price_client import (
    Close,
    Listing,
    PriceServiceError,
    Problem,
    choose,
    crypto_listing,
    fetch_closes,
    fetch_listings,
)

# Captured before the test suite replaces it.
real_connect = price_client.connect


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakePrices]:
    with running(monkeypatch) as fake:
        yield fake


def problem_of(service: FakePrices, answer: Answer) -> Problem:
    service.answers[ISIN_A] = answer
    with pytest.raises(PriceServiceError) as caught:
        fetch_listings(KEY, ISIN_A)
    assert KEY not in str(caught.value)
    return caught.value.problem


def test_connection_goes_to_the_fixed_host_and_verifies_certificates() -> None:
    connection = real_connect()

    assert isinstance(connection, http.client.HTTPSConnection)
    assert (connection.host, connection.port) == ("eodhd.com", 443)
    assert connection._context.verify_mode is ssl.CERT_REQUIRED
    assert connection._context.check_hostname


def test_only_the_isin_and_the_key_are_sent(service: FakePrices) -> None:
    service.listings[ISIN_A] = [listing(ISIN_A)]

    assert fetch_listings(KEY, ISIN_A) == [
        Listing("XETRA", "EUR", Decimal("112.34"), date(2026, 7, 3))
    ]
    assert service.requests == [
        (
            f"/api/search/{ISIN_A}",
            {"api_token": [KEY], "fmt": ["json"], "limit": ["100"]},
        )
    ]


def test_price_is_read_exactly(service: FakePrices) -> None:
    body = json.dumps([listing(ISIN_A, previousClose="?")])
    service.answers[ISIN_A] = Answer(body=body.replace('"?"', "0.1000000001").encode())

    assert fetch_listings(KEY, ISIN_A)[0].price == Decimal("0.1000000001")


@pytest.mark.parametrize(
    "changes",
    [
        {"ISIN": ISIN_B},
        {"ISIN": None},
        {"previousClose": None},
        {"previousClose": 0},
        {"previousClose": -1},
        {"previousCloseDate": None},
        {"previousCloseDate": "0000-00-00"},
        {"Currency": None},
        # Quoted in percent of the nominal value, not per piece.
        {"Type": "BOND"},
        {"Type": None},
    ],
)
def test_unusable_listings_are_left_out(
    service: FakePrices, changes: dict[str, object]
) -> None:
    service.listings[ISIN_A] = [listing(ISIN_A, **changes)]

    assert fetch_listings(KEY, ISIN_A) == []


@pytest.mark.parametrize(
    ("status", "problem"),
    [
        (301, Problem.REDIRECT),
        (401, Problem.KEY_REJECTED),
        (402, Problem.LIMIT_REACHED),
        (403, Problem.KEY_REJECTED),
        (429, Problem.LIMIT_REACHED),
        (500, Problem.UNEXPECTED_STATUS),
    ],
)
def test_refused_requests(service: FakePrices, status: int, problem: Problem) -> None:
    answer = Answer(status, headers={"Location": "/elsewhere"})

    assert problem_of(service, answer) is problem
    assert len(service.requests) == 1


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"no json",
        b"{}",
        b"[1]",
        b'[{"Code": "no exchange"}]',
        b"[" * 100_000,
        json.dumps([listing(ISIN_A, previousClose="high")]).encode(),
        json.dumps([listing(ISIN_A, previousClose=1e12)]).encode(),
        json.dumps([listing(ISIN_A, previousClose=float("nan"))]).encode(),
        json.dumps([listing(ISIN_A)] * 101).encode(),
    ],
)
def test_invalid_answers_are_refused(service: FakePrices, body: bytes) -> None:
    assert problem_of(service, Answer(body=body)) is Problem.INVALID_RESPONSE


def test_other_content_types_are_refused(service: FakePrices) -> None:
    answer = Answer(headers={"Content-Type": "text/html"})

    assert problem_of(service, answer) is Problem.INVALID_RESPONSE


def test_oversized_answers_are_refused(service: FakePrices) -> None:
    answer = Answer(body=b" " * (PRICES_MAX_RESPONSE_BYTES + 1))

    assert problem_of(service, answer) is Problem.RESPONSE_TOO_LARGE


def test_slow_service_times_out(service: FakePrices) -> None:
    assert problem_of(service, Answer(delay=1)) is Problem.TIMEOUT


@pytest.mark.parametrize(
    ("failure", "problem"),
    [
        (ssl.SSLCertVerificationError(), Problem.CERTIFICATE),
        (ConnectionRefusedError(), Problem.UNREACHABLE),
    ],
)
def test_failed_connections(
    monkeypatch: pytest.MonkeyPatch, failure: Exception, problem: Problem
) -> None:
    class Broken:
        def request(self, *args: object, **kwargs: object) -> None:
            raise failure

        def close(self) -> None:
            pass

    monkeypatch.setattr(price_client, "connect", Broken)

    with pytest.raises(PriceServiceError) as caught:
        fetch_listings(KEY, ISIN_A)

    assert caught.value.problem is problem


def on(
    exchange: str, currency: str = "EUR", day: int = 3, primary: bool = False
) -> Listing:
    return Listing(exchange, currency, Decimal(100), date(2026, 7, day), primary)


@pytest.mark.parametrize(
    ("listings", "exchange"),
    [
        ([on("AS", day=6), on("F"), on("XETRA")], "XETRA"),
        ([on("AS"), on("F")], "F"),
        ([on("PA"), on("AS")], "AS"),
        ([on("AS"), on("PA", primary=True)], "PA"),
        # Never another currency, and nothing is converted.
        ([on("XETRA", "USD"), on("AS")], "AS"),
        # A listing that stopped trading does not win.
        ([on("XETRA", day=3), on("AS", day=20)], "AS"),
    ],
)
def test_listing_is_chosen_by_exchange(listings: list[Listing], exchange: str) -> None:
    chosen = choose(listings, "EUR")

    assert chosen is not None
    assert chosen.exchange == exchange


def test_no_listing_in_the_currency_gives_no_price() -> None:
    assert choose([on("LSE", "GBX"), on("SW", "CHF")], "EUR") is None


TODAY = date(2026, 7, 6)


def test_series_leaves_out_today_and_filled_gaps(service: FakePrices) -> None:
    service.series["BTC-USD.CC"] = [
        day("2026-07-02", 100.25),
        day("2026-07-03", 110.5),
        # A missing day, filled with one repeated value.
        day("2026-07-04", 110.5, high=110.5),
        day("2026-07-05", 0),
        # Not finished yet.
        day("2026-07-06", 130),
    ]

    assert fetch_closes(KEY, "BTC-USD.CC", TODAY) == [
        Close(date(2026, 7, 3), Decimal("110.5")),
        Close(date(2026, 7, 2), Decimal("100.25")),
    ]
    assert service.requests == [
        (
            "/api/eod/BTC-USD.CC",
            {
                "api_token": [KEY],
                "fmt": ["json"],
                "from": ["2026-06-22"],
                "to": ["2026-07-05"],
            },
        )
    ]


@pytest.mark.parametrize(
    "body",
    [
        b"{}",
        b'[{"date": "2026-07-03"}]',
        json.dumps([day("yesterday", 1)]).encode(),
        json.dumps([day("2026-07-03", -1)]).encode(),
        json.dumps([day("2026-07-03", 1)] * 16).encode(),
    ],
)
def test_invalid_series_are_refused(service: FakePrices, body: bytes) -> None:
    service.answers["BTC-USD.CC"] = Answer(body=body)

    with pytest.raises(PriceServiceError) as caught:
        fetch_closes(KEY, "BTC-USD.CC", TODAY)

    assert caught.value.problem is Problem.INVALID_RESPONSE


def close(day: int, value: str) -> Close:
    return Close(date(2026, 7, day), Decimal(value))


def test_crypto_price_is_converted_with_the_rate_of_its_day() -> None:
    rates = [close(5, "2"), close(3, "1.1"), close(2, "4")]

    # No rate on the fourth, a Saturday: the one of Friday counts.
    found = crypto_listing([close(4, "100"), close(3, "7")], "USD", "EUR", rates)

    assert found == Listing(
        "CC", "EUR", Decimal("90.909091"), date(2026, 7, 4), converted_from="USD"
    )


def test_crypto_price_in_the_currency_of_the_quote_is_not_converted() -> None:
    assert crypto_listing([close(4, "100.1")], "USD", "USD") == Listing(
        "CC", "USD", Decimal("100.1"), date(2026, 7, 4)
    )


@pytest.mark.parametrize(
    ("closes", "rates"),
    [
        ([], [close(3, "1.1")]),
        ([close(20, "100")], []),
        # Too old, and from after the price.
        ([close(20, "100")], [close(21, "1.1"), close(12, "1.1")]),
        ([close(20, "0.0000001")], [close(20, "1.1")]),
    ],
)
def test_no_crypto_price_without_a_fitting_rate(
    closes: list[Close], rates: list[Close]
) -> None:
    assert crypto_listing(closes, "USD", "EUR", rates) is None
