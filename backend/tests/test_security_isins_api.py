"""The ISIN that the user enters for a WKN, up to the market price."""

from collections.abc import Iterator

import comdirect_documents
import pytest
from broker_documents import ISIN_A
from comdirect_documents import WKN
from conftest import MemoryKeyStore
from fake_prices import FakePrices, listing, running
from fastapi.testclient import TestClient
from test_securities_api import buy, holdings, import_rows, upload
from test_security_prices_api import BASE, ROUTE, SERVICE, switch_on

from finance_overview.main import create_app
from finance_overview.security_isins import is_valid_isin
from finance_overview.security_prices import PriceKeyVault
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema

# Invented, with a valid check digit.
ISIN = "ZZ00INVENT08"
OTHER_ISIN = "ZZ00INVENT99"


@pytest.fixture
def client(key_store: MemoryKeyStore) -> TestClient:
    engine = open_database(profiles.demo_profile(), key_store)
    upgrade_schema(engine)
    app = create_app(database=engine, price_keys=PriceKeyVault(key_store, SERVICE))
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


@pytest.fixture
def depot(client: TestClient) -> int:
    body = {"name": "Invented depot", "type": "securities"}
    return client.post("/api/accounts", json=body).json()["id"]


@pytest.fixture
def service(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakePrices]:
    with running(monkeypatch) as fake:
        yield fake


def import_comdirect(client: TestClient, depot: int) -> int:
    data = comdirect_documents.export(comdirect_documents.trade())
    shown = client.post("/api/imports/preview", json=upload(data, depot)).json()
    body = upload(data, depot, token=shown["token"], decisions=[])
    response = client.post("/api/imports", json=body)
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def set_isin(client: TestClient, isin: str | None, symbol: str = WKN):
    body = {"symbol": symbol, "isin": isin}
    return client.put("/api/securities/isin", json=body)


@pytest.mark.parametrize(
    ("isin", "valid"),
    [
        (ISIN, True),
        (OTHER_ISIN, True),
        # One digit changed, two digits swapped, and wrong forms.
        ("ZZ00INVENT07", False),
        ("ZZ00INVENT80", False),
        ("ZZ00INVENT0", False),
        ("ZZ00INVENT0A", False),
        ("0000INVENT08", False),
        ("zz00invent08", False),
        ("", False),
    ],
)
def test_the_check_digit_decides(isin: str, valid: bool) -> None:
    assert is_valid_isin(isin) is valid


def test_an_entered_isin_gives_a_wkn_its_price(
    client: TestClient, depot: int, service: FakePrices
) -> None:
    import_comdirect(client, depot)
    service.listings[ISIN] = [listing(ISIN, previousClose=120)]
    switch_on(client)
    assert client.post(f"{ROUTE}/refresh").status_code == 200
    (before,) = holdings(client)
    assert service.asked == []
    assert (before["takes_isin"], before["isin"], before["price"]) == (True, None, None)

    response = set_isin(client, " zz00 invent08 ")

    assert (response.status_code, response.json()) == (
        200,
        {"symbol": WKN, "isin": ISIN},
    )
    assert client.post(f"{ROUTE}/refresh").status_code == 200
    # Only the ISIN is sent, never the WKN.
    assert service.asked == [ISIN]
    (after,) = holdings(client)
    assert (after["symbol"], after["isin"], after["price"]) == (WKN, ISIN, "120")
    assert after["market_value_minor"] == 300_00
    (worth,) = client.get("/api/net-worth").json()["accounts"]
    assert (worth["basis"], worth["value_minor"]) == ("market", 300_00)


def test_another_isin_drops_the_price_of_the_wrong_one(
    client: TestClient, depot: int, service: FakePrices
) -> None:
    import_comdirect(client, depot)
    service.listings[ISIN] = [listing(ISIN)]
    switch_on(client)
    set_isin(client, ISIN)
    client.post(f"{ROUTE}/refresh")
    assert holdings(client)[0]["price"] is not None

    set_isin(client, OTHER_ISIN)
    assert holdings(client)[0]["price"] is None

    set_isin(client, ISIN)
    assert holdings(client)[0]["price"] is not None
    set_isin(client, None)
    (removed,) = holdings(client)
    assert (removed["isin"], removed["price"]) == (None, None)


def test_a_security_at_two_banks_is_asked_for_once(
    client: TestClient, depot: int, service: FakePrices
) -> None:
    body = {"name": "Second invented depot", "type": "securities"}
    second = client.post("/api/accounts", json=body).json()["id"]
    import_comdirect(client, depot)
    import_rows(client, second, buy("1", "-100.00", symbol=ISIN))
    service.listings[ISIN] = [listing(ISIN)]
    switch_on(client)
    set_isin(client, ISIN)

    client.post(f"{ROUTE}/refresh")

    assert service.asked == [ISIN]
    assert [row["price"] for row in holdings(client)] == ["112.34", "112.34"]


def test_the_isin_survives_undoing_and_repeating_the_import(
    client: TestClient, depot: int
) -> None:
    batch = import_comdirect(client, depot)
    set_isin(client, ISIN)

    assert client.delete(f"/api/imports/{batch}").status_code == 204
    import_comdirect(client, depot)

    assert holdings(client)[0]["isin"] == ISIN


def test_an_invalid_isin_is_refused_and_not_repeated(
    client: TestClient, depot: int
) -> None:
    import_comdirect(client, depot)

    response = set_isin(client, "ZZ00INVENT07")

    assert (response.status_code, response.json()) == (422, {"detail": "invalid_isin"})
    assert holdings(client)[0]["isin"] is None


def test_only_a_known_wkn_takes_an_isin(client: TestClient, depot: int) -> None:
    import_rows(client, depot, buy("1", "-100.00"))

    assert holdings(client)[0]["takes_isin"] is False
    unneeded = set_isin(client, ISIN, symbol=ISIN_A)
    assert (unneeded.status_code, unneeded.json()["detail"]) == (
        409,
        "isin_not_allowed",
    )
    unknown = set_isin(client, ISIN, symbol="NONE01")
    assert (unknown.status_code, unknown.json()["detail"]) == (
        404,
        "security_not_found",
    )
