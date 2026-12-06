"""Contracts: terms, deadlines, lead time, categories, and linked payments."""

from datetime import date

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_recurring_api import BASE, Ledger, confirm

from finance_overview import contracts, recurring
from finance_overview.main import create_app
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.models import Contract, ContractSeries

TODAY = date(2026, 7, 5)

INSURANCE = {
    "name": "Invented household insurance",
    "provider": "Invented Insurer",
    "contract_number": "INV-0001",
    "start_date": "2025-01-01",
    "minimum_term": {"count": 24, "unit": "months"},
    "renewal": "fixed",
    "renewal_period": {"count": 1, "unit": "years"},
    "notice_period": {"count": 3, "unit": "months"},
}


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    schema.upgrade_schema(engine)
    return engine


@pytest.fixture
def client(engine: sa.Engine) -> TestClient:
    app = create_app(database=engine)
    app.dependency_overrides[recurring.today] = lambda: TODAY
    app.dependency_overrides[contracts.today] = lambda: TODAY
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


@pytest.fixture
def ledger(engine: sa.Engine) -> Ledger:
    return Ledger(engine)


def create(client: TestClient, data: dict) -> dict:
    response = client.post("/api/contracts", json=data)
    assert response.status_code == 201, response.json()
    return response.json()


def listed(client: TestClient) -> dict:
    response = client.get("/api/contracts")
    assert response.status_code == 200, response.json()
    return response.json()


def confirmed_series(client: TestClient, ledger: Ledger, minor: int = -999) -> int:
    response = confirm(client, ledger.monthly(4, minor))
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def test_a_contract_with_a_name_only_is_incomplete(client: TestClient) -> None:
    contract = create(client, {"name": "Invented gym"})

    assert contract["status"] == "active"
    assert contract["schedule"] == {
        "missing": ["start", "minimum_term", "renewal"],
        "end": None,
        "deadline": None,
        "missed": None,
        "term_over": False,
        "steps": [],
    }
    assert contract["due_soon"] is False
    assert contract["series"] == []
    assert contract["comparison"]["status"] == "no_price"


def test_a_complete_contract_shows_its_deadline_and_how_it_was_derived(
    client: TestClient,
) -> None:
    contract = create(client, INSURANCE)

    assert contract["schedule"]["missing"] == []
    assert contract["schedule"]["end"] == "2026-12-31"
    assert contract["schedule"]["deadline"] == "2026-09-30"
    assert contract["schedule"]["steps"] == [
        {"kind": "start", "day": "2025-01-01", "duration": None, "times": None},
        {
            "kind": "minimum_term",
            "day": "2026-12-31",
            "duration": {"count": 24, "unit": "months"},
            "times": None,
        },
        {
            "kind": "notice_period",
            "day": "2026-09-30",
            "duration": {"count": 3, "unit": "months"},
            "times": None,
        },
    ]
    assert contract["contract_number"] == "INV-0001"


def test_contracts_are_listed_by_name_and_stored(
    client: TestClient, engine: sa.Engine
) -> None:
    create(client, {"name": "zebra invented"})
    create(client, {"name": "Alpha invented"})

    names = [c["name"] for c in listed(client)["items"]]

    assert names == ["Alpha invented", "zebra invented"]
    with Session(engine) as session:
        assert len(session.scalars(sa.select(Contract)).all()) == 2


def test_lead_time_decides_which_deadlines_are_due_soon(client: TestClient) -> None:
    create(client, INSURANCE)

    assert listed(client)["lead_days"] == 30
    assert listed(client)["items"][0]["due_soon"] is False

    response = client.put("/api/contracts/settings", json={"lead_days": 90})

    assert response.status_code == 200
    assert response.json() == {"lead_days": 90}
    assert listed(client)["lead_days"] == 90
    assert listed(client)["items"][0]["due_soon"] is True


@pytest.mark.parametrize("lead_days", [-1, 366, "30", None])
def test_invalid_lead_time_is_refused(client: TestClient, lead_days: object) -> None:
    response = client.put("/api/contracts/settings", json={"lead_days": lead_days})

    assert response.status_code == 422


def test_cancelled_contract_has_no_deadline_and_is_not_due(client: TestClient) -> None:
    client.put("/api/contracts/settings", json={"lead_days": 365})
    contract = create(
        client, INSURANCE | {"status": "cancelled", "cancelled_on": "2026-07-01"}
    )

    assert contract["schedule"]["end"] == "2026-12-31"
    assert contract["schedule"]["deadline"] is None
    assert contract["due_soon"] is False


def test_passed_deadline_is_shown_as_missed(engine: sa.Engine) -> None:
    app = create_app(database=engine)
    app.dependency_overrides[contracts.today] = lambda: date(2026, 10, 1)
    client = TestClient(app, base_url=BASE, headers={"Origin": BASE})

    contract = create(client, INSURANCE)

    assert contract["schedule"]["missed"] == {
        "deadline": "2026-09-30",
        "end": "2026-12-31",
    }
    assert contract["schedule"]["deadline"] == "2027-09-30"


def test_changing_a_contract_replaces_its_data(client: TestClient) -> None:
    contract = create(client, INSURANCE)

    response = client.put(
        f"/api/contracts/{contract['id']}",
        json={"name": "Invented renamed", "manual_end_date": "2026-08-31"},
    )

    assert response.status_code == 200
    changed = response.json()
    assert changed["name"] == "Invented renamed"
    assert changed["provider"] is None
    assert changed["start_date"] is None
    assert changed["schedule"]["missing"] == ["renewal"]


def test_deleting_a_contract_keeps_its_series(
    client: TestClient, ledger: Ledger
) -> None:
    series_id = confirmed_series(client, ledger)
    contract = create(client, INSURANCE | {"series_ids": [series_id]})

    response = client.delete(f"/api/contracts/{contract['id']}")

    assert response.status_code == 204
    assert listed(client)["items"] == []
    assert client.post("/api/recurring/detect").json()["series"][0]["id"] == series_id


@pytest.mark.parametrize("method", ["put", "delete"])
def test_unknown_contract_is_not_found(client: TestClient, method: str) -> None:
    response = client.request(method, "/api/contracts/99", json={"name": "Invented"})

    assert response.status_code == 404
    assert response.json() == {"detail": "contract_not_found"}


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 101},
        {"name": "Invented\ncontract"},
        {"unknown": 1},
        {"start_date": "1899-12-31"},
        {"start_date": "2200-01-01"},
        {"minimum_term": {"count": 101, "unit": "years"}},
        {"minimum_term": {"count": -1, "unit": "months"}},
        {"minimum_term": {"count": "12", "unit": "months"}},
        {"notice_period": {"count": 1, "unit": "decades"}},
        {"renewal": "none"},
        {"renewal_period": {"count": 0, "unit": "years"}},
        {"manual_notice_deadline": "2026-01-01"},
        {"manual_end_date": "2026-01-01", "manual_notice_deadline": "2026-01-02"},
        {"cancelled_on": "2026-01-01"},
        {"status": "paused"},
        {"series_ids": [1, 1]},
        {"price": {"amount": "1", "currency": "EURO"}},
    ],
)
def test_invalid_contracts_are_refused(client: TestClient, changes: dict) -> None:
    response = client.post("/api/contracts", json=INSURANCE | changes)

    assert response.status_code == 422
    assert listed(client)["items"] == []


@pytest.mark.parametrize("amount", ["12.345", "-1.00", "abc", "1e3"])
def test_invalid_price_is_refused(client: TestClient, amount: str) -> None:
    response = client.post(
        "/api/contracts",
        json=INSURANCE | {"price": {"amount": amount, "currency": "EUR"}},
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "invalid_price"}


def test_price_is_stored_exactly(client: TestClient) -> None:
    contract = create(
        client,
        INSURANCE
        | {
            "price": {"amount": "12.50", "currency": "EUR"},
            "payment_interval": "monthly",
        },
    )

    assert contract["price_minor"] == 1250
    assert contract["currency"] == "EUR"
    assert contract["currency_exponent"] == 2


def test_unknown_category_is_not_found(client: TestClient) -> None:
    response = client.post("/api/contracts", json=INSURANCE | {"category_id": 9999})

    assert response.status_code == 404
    assert response.json() == {"detail": "category_not_found"}


def test_deleting_a_category_moves_its_contracts(client: TestClient) -> None:
    categories = {c["name"]: c["id"] for c in client.get("/api/categories").json()}
    contract = create(client, INSURANCE | {"category_id": categories["Versicherungen"]})

    response = client.delete(
        f"/api/categories/{categories['Versicherungen']}",
        params={"replacement_id": categories["Sonstiges"]},
    )

    assert response.status_code == 200
    [moved] = listed(client)["items"]
    assert moved["id"] == contract["id"]
    assert moved["category_id"] == categories["Sonstiges"]


@pytest.mark.parametrize(
    ("price", "difference"), [("9.99", 0), ("8.99", 1200), ("10.99", -1200)]
)
def test_agreed_and_paid_amounts_are_compared_per_year(
    client: TestClient, ledger: Ledger, price: str, difference: int
) -> None:
    series_id = confirmed_series(client, ledger)

    contract = create(
        client,
        INSURANCE
        | {
            "price": {"amount": price, "currency": "EUR"},
            "payment_interval": "monthly",
            "series_ids": [series_id],
        },
    )

    assert [s["id"] for s in contract["series"]] == [series_id]
    assert contract["series"][0]["yearly_minor"] == -11988
    assert contract["comparison"]["status"] == "compared"
    assert contract["comparison"]["paid_yearly_minor"] == 11988
    assert contract["comparison"]["difference_yearly_minor"] == difference


def test_different_currencies_are_not_compared(
    client: TestClient, ledger: Ledger
) -> None:
    series_id = confirmed_series(client, ledger)

    contract = create(
        client,
        INSURANCE
        | {
            "price": {"amount": "9.99", "currency": "CHF"},
            "payment_interval": "monthly",
            "series_ids": [series_id],
        },
    )

    assert contract["comparison"]["status"] == "different_currency"
    assert contract["comparison"]["difference_yearly_minor"] is None


def test_ended_series_pays_nothing(client: TestClient, ledger: Ledger) -> None:
    series_id = confirmed_series(client, ledger)
    client.patch(f"/api/recurring/series/{series_id}", json={"ended": True})

    contract = create(
        client,
        INSURANCE
        | {
            "price": {"amount": "9.99", "currency": "EUR"},
            "payment_interval": "monthly",
            "series_ids": [series_id],
        },
    )

    assert contract["comparison"]["status"] == "no_payments"


def test_unknown_series_cannot_be_linked(client: TestClient) -> None:
    response = client.post("/api/contracts", json=INSURANCE | {"series_ids": [42]})

    assert response.status_code == 404
    assert response.json() == {"detail": "series_not_found"}


def test_rejected_series_cannot_be_linked(client: TestClient, ledger: Ledger) -> None:
    client.post(
        "/api/recurring/rejections", json={"transaction_ids": ledger.monthly(4)}
    )
    [rejected] = client.post("/api/recurring/detect").json()["rejected"]

    response = client.post(
        "/api/contracts", json=INSURANCE | {"series_ids": [rejected["id"]]}
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "series_not_confirmed"}


def test_series_pays_for_one_contract_only(client: TestClient, ledger: Ledger) -> None:
    series_id = confirmed_series(client, ledger)
    first = create(client, INSURANCE | {"series_ids": [series_id]})

    response = client.post(
        "/api/contracts", json=INSURANCE | {"series_ids": [series_id]}
    )
    again = client.put(
        f"/api/contracts/{first['id']}",
        json=INSURANCE | {"name": "Invented changed", "series_ids": [series_id]},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "series_linked"}
    assert again.status_code == 200


def test_unlinking_a_series_keeps_the_contract(
    client: TestClient, ledger: Ledger, engine: sa.Engine
) -> None:
    series_id = confirmed_series(client, ledger)
    contract = create(client, INSURANCE | {"series_ids": [series_id]})

    response = client.put(f"/api/contracts/{contract['id']}", json=INSURANCE)

    assert response.json()["series"] == []
    with Session(engine) as session:
        assert session.scalars(sa.select(ContractSeries)).all() == []


def test_taking_back_a_series_removes_its_link(
    client: TestClient, ledger: Ledger
) -> None:
    series_id = confirmed_series(client, ledger)
    create(client, INSURANCE | {"series_ids": [series_id]})

    client.delete(f"/api/recurring/series/{series_id}")

    [contract] = listed(client)["items"]
    assert contract["series"] == []
    assert contract["comparison"]["status"] == "no_price"


def test_merged_series_keeps_paying_for_the_contract(
    client: TestClient, ledger: Ledger
) -> None:
    old = confirmed_series(client, ledger)
    new = confirm(
        client, ledger.monthly(3, -1299, start=6, name="Invented Successor")
    ).json()["id"]
    contract = create(client, INSURANCE | {"series_ids": [old]})

    response = client.post(
        f"/api/recurring/series/{new}/merge", json={"series_id": old}
    )

    assert response.status_code == 200
    [listed_contract] = listed(client)["items"]
    assert listed_contract["id"] == contract["id"]
    assert [s["id"] for s in listed_contract["series"]] == [new]
