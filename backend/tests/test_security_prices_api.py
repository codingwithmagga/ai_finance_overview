"""Market prices from the settings to the holdings, with a stand-in service."""

import logging
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
import sqlalchemy as sa
from broker_documents import ISIN_A, ISIN_B, NAME_B
from conftest import MemoryKeyStore
from fake_prices import KEY, Answer, FakePrices, day, listing, running
from fastapi.testclient import TestClient
from test_securities_api import buy, holdings, import_rows, sell

from finance_overview.main import create_app
from finance_overview.price_client import Problem
from finance_overview.security_prices import (
    PriceKeyVault,
    PriceSettings,
    PriceState,
    is_due,
    refresh,
)
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.models import SecurityPrice, Setting
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
SERVICE = profiles.demo_profile().key_service
ROUTE = "/api/securities/prices"


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    upgrade_schema(engine)
    return engine


@pytest.fixture
def vault(key_store: MemoryKeyStore) -> PriceKeyVault:
    return PriceKeyVault(key_store, SERVICE)


@pytest.fixture
def client(engine: sa.Engine, vault: PriceKeyVault) -> TestClient:
    app = create_app(database=engine, price_keys=vault)
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


@pytest.fixture
def depot(client: TestClient) -> int:
    body = {"name": "Invented depot", "type": "securities"}
    return client.post("/api/accounts", json=body).json()["id"]


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakePrices]:
    with running(monkeypatch) as fake:
        yield fake


def switch_on(client: TestClient, **changes: object) -> dict:
    body = {"enabled": True, "daily": False, "key": KEY} | changes
    response = client.put(ROUTE, json=body)
    assert response.status_code == 200, response.json()
    return response.json()


def refused(client: TestClient) -> tuple[int, str]:
    response = client.post(f"{ROUTE}/refresh")
    return response.status_code, response.json()["detail"]


def test_connection_is_off_by_default_and_sends_nothing(
    client: TestClient, depot: int, service: FakePrices
) -> None:
    import_rows(client, depot, buy("2", "-200.00"))

    assert client.get(ROUTE).json() == {
        "enabled": False,
        "daily": False,
        "key_stored": False,
        "last_success_at": None,
        "last_attempt_at": None,
        "last_problem": None,
    }
    assert refused(client) == (409, "prices_disabled")
    assert service.requests == []


def test_key_is_kept_in_the_keyring_only(
    client: TestClient, engine: sa.Engine, key_store: MemoryKeyStore
) -> None:
    shown = switch_on(client)

    assert shown["key_stored"] is True
    assert KEY not in str(shown)
    assert key_store.price_keys == {SERVICE: KEY}
    with engine.connect() as connection:
        values = connection.scalars(sa.select(Setting.value)).all()
    assert not any(KEY in value for value in values)
    # Leaving the key out keeps it.
    body = {"enabled": True, "daily": True}
    assert client.put(ROUTE, json=body).json()["key_stored"] is True


def test_switching_on_needs_a_key(client: TestClient) -> None:
    response = client.put(ROUTE, json={"enabled": True, "daily": False})

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "prices_key_missing",
    )
    assert client.get(ROUTE).json()["enabled"] is False


@pytest.mark.parametrize("key", ["", "a b", "a&b=c", "a\r\nX: 1", "ä", "a" * 129])
def test_unusable_keys_are_refused_and_not_repeated(
    client: TestClient, key: str
) -> None:
    body = {"enabled": True, "daily": False, "key": key}
    response = client.put(ROUTE, json=body)

    assert response.status_code == 422
    assert not key or key not in response.text


def test_deleting_the_key_switches_the_connection_off(
    client: TestClient, key_store: MemoryKeyStore
) -> None:
    switch_on(client, daily=True)

    shown = client.delete(f"{ROUTE}/key").json()

    assert (shown["enabled"], shown["daily"], shown["key_stored"]) == (
        False,
        True,
        False,
    )
    assert key_store.price_keys == {}


def test_locked_keyring_is_reported(
    client: TestClient, key_store: MemoryKeyStore
) -> None:
    switch_on(client)
    key_store.unavailable = True

    assert client.get(ROUTE).status_code == 503
    assert refused(client) == (503, "keyring_unavailable")


def test_price_gives_value_and_gain(
    client: TestClient, depot: int, service: FakePrices
) -> None:
    import_rows(client, depot, buy("1.5", "-150.00"))
    before = holdings(client)[0]
    assert before["price"] is None
    assert before["market_value_minor"] is None
    assert before["gain_minor"] is None
    service.listings[ISIN_A] = [listing(ISIN_A)]
    switch_on(client)

    shown = client.post(f"{ROUTE}/refresh")

    assert shown.status_code == 200, shown.json()
    assert shown.json()["last_success_at"] is not None
    after = holdings(client)[0]
    assert after["price"] == "112.34"
    assert after["price_date"] == "2026-07-03"
    assert after["price_exchange"] == "XETRA"
    assert after["price_converted_from"] is None
    assert after["market_value_minor"] == 16851
    assert after["gain_minor"] == 1851
    assert after["invested_minor"] == 15000


def test_only_held_securities_with_a_known_symbol_are_asked_for(
    client: TestClient, depot: int, service: FakePrices
) -> None:
    import_rows(
        client,
        depot,
        buy("1", "-100.00", ref="b1"),
        buy("1", "-50.00", ref="b2", symbol=ISIN_B, name=NAME_B),
        sell("1", "60.00", ref="s1", symbol=ISIN_B, name=NAME_B),
        buy("0.1", "-40.00", ref="b3", symbol="XYZ", name="Invented coin"),
    )
    switch_on(client)

    assert client.post(f"{ROUTE}/refresh").status_code == 200
    assert service.asked == [ISIN_A]


def test_cryptocurrencies_are_converted_with_one_exchange_rate(
    client: TestClient,
    engine: sa.Engine,
    vault: PriceKeyVault,
    depot: int,
    service: FakePrices,
) -> None:
    import_rows(
        client,
        depot,
        buy("0.5", "-20.00", ref="b1", symbol="BTC", name="Bitcoin"),
        buy("2", "-50.00", ref="b2", symbol="ETH", name="Ethereum"),
    )
    service.series = {
        "BTC-USD.CC": [day("2026-07-04", 110)],
        "ETH-USD.CC": [day("2026-07-04", 22)],
        "EURUSD.FOREX": [day("2026-07-03", 1.1)],
    }
    switch_on(client)

    state = refresh(engine, vault, NOW)

    assert state.last_problem is None
    assert service.asked == ["BTC-USD.CC", "EURUSD.FOREX", "ETH-USD.CC"]
    bitcoin, ethereum = holdings(client)
    assert bitcoin["price"] == "100"
    assert bitcoin["price_date"] == "2026-07-04"
    assert bitcoin["price_exchange"] == "CC"
    assert bitcoin["price_converted_from"] == "USD"
    assert bitcoin["market_value_minor"] == 5000
    assert ethereum["market_value_minor"] == 4000
    assert ethereum["gain_minor"] == -1000


def test_price_in_another_currency_is_not_used(
    client: TestClient, depot: int, service: FakePrices
) -> None:
    import_rows(client, depot, buy("1", "-100.00"))
    service.listings[ISIN_A] = [listing(ISIN_A, Currency="USD")]
    switch_on(client)

    assert client.post(f"{ROUTE}/refresh").status_code == 200
    assert holdings(client)[0]["price"] is None


def test_newest_price_counts_and_a_day_is_stored_once(
    client: TestClient, engine: sa.Engine, depot: int, service: FakePrices
) -> None:
    import_rows(client, depot, buy("1", "-100.00"))
    switch_on(client)
    for close, on_day in (
        (110, "2026-07-02"),
        (120, "2026-07-03"),
        (121, "2026-07-03"),
    ):
        service.listings[ISIN_A] = [
            listing(ISIN_A, previousClose=close, previousCloseDate=on_day)
        ]
        assert client.post(f"{ROUTE}/refresh").status_code == 200

    assert holdings(client)[0]["price"] == "121"
    with engine.connect() as connection:
        count = sa.select(sa.func.count(SecurityPrice.id))
        assert connection.scalar(count) == 2


def test_failure_keeps_prices_and_reports_the_problem(
    client: TestClient,
    depot: int,
    service: FakePrices,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    import_rows(client, depot, buy("1", "-100.00"))
    service.listings[ISIN_A] = [listing(ISIN_A)]
    switch_on(client)
    assert client.post(f"{ROUTE}/refresh").status_code == 200
    succeeded = client.get(ROUTE).json()["last_success_at"]
    service.answers[ISIN_A] = Answer(402)

    assert refused(client) == (502, "prices_limit_reached")

    state = client.get(ROUTE).json()
    assert state["last_problem"] == "prices_limit_reached"
    assert state["last_success_at"] == succeeded
    assert holdings(client)[0]["price"] == "112.34"
    assert KEY not in caplog.text
    assert ISIN_A not in caplog.text


def test_first_problem_ends_the_fetch_and_the_oldest_price_comes_first(
    client: TestClient, depot: int, service: FakePrices
) -> None:
    import_rows(
        client,
        depot,
        buy("1", "-100.00", ref="b1"),
        buy("1", "-50.00", ref="b2", symbol=ISIN_B, name=NAME_B),
    )
    service.listings[ISIN_A] = [listing(ISIN_A)]
    service.answers[ISIN_B] = Answer(402)
    switch_on(client)

    assert refused(client) == (502, "prices_limit_reached")
    assert refused(client) == (502, "prices_limit_reached")

    # The one that arrived is kept, and the other one goes first next time.
    assert service.asked == [ISIN_A, ISIN_B, ISIN_B]
    assert [row["price"] for row in holdings(client)] == ["112.34", None]


NOW = datetime(2026, 7, 5, 8, 0, tzinfo=UTC)
ON = PriceSettings(enabled=True, daily=True)


def attempt(hours_ago: float, problem: str | None = None) -> PriceState:
    return PriceState(
        last_attempt_at=NOW - timedelta(hours=hours_ago), last_problem=problem
    )


@pytest.mark.parametrize(
    ("settings", "state", "due"),
    [
        (PriceSettings(), PriceState(), False),
        (PriceSettings(enabled=True), PriceState(), False),
        (PriceSettings(daily=True), PriceState(), False),
        (ON, PriceState(), True),
        (ON, attempt(1), False),
        (ON, attempt(9), True),
        # A start without a network is made up for soon, but not at once.
        (ON, attempt(0.5, Problem.UNREACHABLE), False),
        (ON, attempt(1.5, Problem.UNREACHABLE), True),
        # The limit holds for the day.
        (ON, attempt(1.5, Problem.LIMIT_REACHED), False),
        (ON, attempt(9, Problem.LIMIT_REACHED), True),
    ],
)
def test_daily_fetch_is_due(
    settings: PriceSettings, state: PriceState, due: bool
) -> None:
    assert is_due(settings, state, NOW) is due


def test_schedule_needs_a_database_and_the_key_entry() -> None:
    with pytest.raises(ValueError, match="scheduled prices"):
        create_app(schedule_prices=True)


def test_running_app_fetches_due_prices_at_its_start(
    client: TestClient,
    engine: sa.Engine,
    vault: PriceKeyVault,
    depot: int,
    service: FakePrices,
) -> None:
    import_rows(client, depot, buy("1", "-100.00"))
    service.listings[ISIN_A] = [listing(ISIN_A)]
    switch_on(client, daily=True)
    app = create_app(database=engine, price_keys=vault, schedule_prices=True)

    with TestClient(app):
        deadline = time.monotonic() + 30
        while not service.requests and time.monotonic() < deadline:
            time.sleep(0.05)
        # Waits for a running fetch, so that its prices are stored.
        refresh(engine, vault)

    assert holdings(client)[0]["price"] == "112.34"
