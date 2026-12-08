"""Contracts: terms, deadlines, lead time, categories, and linked payments."""

from datetime import UTC, date, datetime

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_recurring_api import BASE, Ledger, confirm, detect, reject

from finance_overview import contracts, recurring
from finance_overview.main import create_app
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.models import (
    Contract,
    ContractSeries,
    ImportBatch,
    Transaction,
)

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


def test_a_series_names_the_contract_it_pays_for(
    client: TestClient, ledger: Ledger
) -> None:
    linked_id = confirmed_series(client, ledger)
    other = confirm(client, ledger.monthly(4, -1500, name="Invented Gym"))
    contract = create(client, INSURANCE | {"series_ids": [linked_id]})
    ledger.monthly(4, -700, name="Invented Newspaper")

    overview = detect(client)

    contracts_by_series = {s["id"]: s["contract"] for s in overview["series"]}
    assert contracts_by_series == {
        linked_id: {"id": contract["id"], "name": INSURANCE["name"]},
        other.json()["id"]: None,
    }
    assert [s["contract"] for s in overview["suggestions"]] == [None]
    assert other.json()["contract"] is None


def test_payments_of_a_linked_series_cannot_be_rejected(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    series_id = confirm(client, ids).json()["id"]
    create(client, INSURANCE | {"series_ids": [series_id]})

    response = reject(client, ids)

    assert response.status_code == 409
    assert response.json() == {"detail": "already_in_series"}
    [contract] = listed(client)["items"]
    assert [s["id"] for s in contract["series"]] == [series_id]


def test_undo_preview_names_the_contracts_that_lose_a_series(
    client: TestClient, ledger: Ledger
) -> None:
    series_id = confirmed_series(client, ledger)
    contract = create(client, INSURANCE | {"series_ids": [series_id]})
    create(client, {"name": "Invented gym"})

    response = client.get(f"/api/imports/{ledger.batch_id}/undo")

    assert response.status_code == 200, response.json()
    assert response.json()["unlinked_contracts"] == [
        {"id": contract["id"], "name": INSURANCE["name"]}
    ]


def test_undo_preview_skips_a_series_that_keeps_payments(
    client: TestClient, ledger: Ledger, engine: sa.Engine
) -> None:
    ids = ledger.monthly(4)
    with Session(engine) as session, session.begin():
        later = ImportBatch(
            account_id=ledger.account_id,
            source_name="invented later",
            source_format="invented",
            imported_at=datetime(2026, 6, 1, tzinfo=UTC),
        )
        session.add(later)
        session.flush()
        session.get(Transaction, ids[-1]).import_batch_id = later.id
    series_id = confirm(client, ids).json()["id"]
    create(client, INSURANCE | {"series_ids": [series_id]})

    response = client.get(f"/api/imports/{ledger.batch_id}/undo")

    assert response.json()["unlinked_contracts"] == []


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


# Contracts and their payments share one category


def category(client: TestClient, name: str) -> int:
    categories = client.get("/api/categories").json()
    return next(c["id"] for c in categories if c["name"] == name)


def add_rule(client: TestClient, category_id: int, counterparty: str) -> int:
    condition = {"field": "counterparty", "operator": "contains", "value": counterparty}
    response = client.post(
        "/api/rules", json={"category_id": category_id, "conditions": [condition]}
    )
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def detail(client: TestClient, transaction_id: int) -> dict:
    response = client.get(f"/api/transactions/{transaction_id}")
    assert response.status_code == 200, response.json()
    return response.json()


def categories_of(client: TestClient, ids: list[int]) -> dict[int, tuple[int, str]]:
    """Category and source of each categorized transaction among the ids."""
    result = {}
    for id_ in ids:
        assignment = detail(client, id_)["category"]
        if assignment is not None:
            result[id_] = (assignment["category_id"], assignment["source"])
    return result


def series_of(client: TestClient, ids: list[int]) -> int:
    response = confirm(client, ids)
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def change(client: TestClient, contract: dict, **values: object) -> dict:
    data = INSURANCE | {
        "category_id": contract["category_id"],
        "series_ids": [s["id"] for s in contract["series"]],
    }
    response = client.put(f"/api/contracts/{contract['id']}", json=data | values)
    assert response.status_code == 200, response.json()
    return response.json()


def assign(client: TestClient, transaction_id: int, category_id: int | None) -> None:
    response = client.put(
        f"/api/transactions/{transaction_id}/category",
        json={"category_id": category_id},
    )
    assert response.status_code == 200, response.json()


def only_contract(client: TestClient) -> dict:
    [contract] = listed(client)["items"]
    return contract


def test_contract_category_reaches_its_payments(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    insurance = category(client, "Versicherungen")

    create(
        client,
        INSURANCE | {"category_id": insurance, "series_ids": [series_of(client, ids)]},
    )

    assert categories_of(client, ids) == {id_: (insurance, "contract") for id_ in ids}
    assert detail(client, ids[0])["contract"]["name"] == INSURANCE["name"]


def test_payment_without_a_contract_names_none(
    client: TestClient, ledger: Ledger
) -> None:
    [id_] = ledger.monthly(1)

    assert detail(client, id_)["contract"] is None


def test_contract_wins_over_rules_and_manual_decisions_win_over_contracts(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    insurance, pets = category(client, "Versicherungen"), category(client, "Tiere")
    add_rule(client, category(client, "Sonstiges"), "Invented Streaming")
    series_id = series_of(client, ids)
    assign(client, ids[0], pets)

    # The contract keeps the category it is given; the payment keeps its own.
    contract = change(
        client, create(client, INSURANCE), category_id=insurance, series_ids=[series_id]
    )

    result = categories_of(client, ids)
    assert contract["category_id"] == insurance
    assert result[ids[0]] == (pets, "manual")
    assert {result[i] for i in ids[1:]} == {(insurance, "contract")}


def test_changing_or_removing_the_contract_updates_its_payments(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    other, insurance = category(client, "Sonstiges"), category(client, "Versicherungen")
    rule_id = add_rule(client, other, "Invented Streaming")
    contract = create(
        client,
        INSURANCE | {"category_id": insurance, "series_ids": [series_of(client, ids)]},
    )

    contract = change(client, contract, category_id=category(client, "Gesundheit"))
    assert set(categories_of(client, ids).values()) == {
        (category(client, "Gesundheit"), "contract")
    }

    contract = change(client, contract, category_id=None)
    assert set(categories_of(client, ids).values()) == {(other, "rule")}
    assert detail(client, ids[0])["category"]["rule_id"] == rule_id

    change(client, contract, category_id=insurance)
    client.delete(f"/api/contracts/{contract['id']}")
    assert set(categories_of(client, ids).values()) == {(other, "rule")}


def test_unlinking_or_forgetting_the_series_hands_payments_back(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    insurance = category(client, "Versicherungen")
    series_id = series_of(client, ids)
    contract = create(
        client, INSURANCE | {"category_id": insurance, "series_ids": [series_id]}
    )

    contract = change(client, contract, series_ids=[])
    assert categories_of(client, ids) == {}

    change(client, contract, series_ids=[series_id])
    assert len(categories_of(client, ids)) == 4
    client.delete(f"/api/recurring/series/{series_id}")
    assert categories_of(client, ids) == {}


def test_new_and_merged_payments_take_the_contract_category(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    insurance = category(client, "Versicherungen")
    series_id = series_of(client, ids)
    create(client, INSURANCE | {"category_id": insurance, "series_ids": [series_id]})
    later = ledger.monthly(1, start=5)
    detect(client)
    assert categories_of(client, later) == {later[0]: (insurance, "contract")}

    merged = ledger.monthly(4, start=7, minor=-1299)
    response = client.post(
        f"/api/recurring/series/{series_id}/merge",
        json={"series_id": series_of(client, merged)},
    )

    assert response.status_code == 200, response.json()
    assert categories_of(client, merged) == {
        id_: (insurance, "contract") for id_ in merged
    }


def test_categorizing_a_payment_categorizes_an_uncategorized_contract(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    pets = category(client, "Tiere")
    create(client, INSURANCE | {"series_ids": [series_of(client, ids)]})

    assign(client, ids[0], pets)

    assert only_contract(client)["category_id"] == pets
    result = categories_of(client, ids)
    assert result[ids[0]] == (pets, "manual")
    assert {result[i] for i in ids[1:]} == {(pets, "contract")}


def test_bulk_categorizing_payments_categorizes_their_contract(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    pets = category(client, "Tiere")
    create(client, INSURANCE | {"series_ids": [series_of(client, ids)]})

    response = client.put(
        "/api/transactions/category",
        json={"transaction_ids": ids[:2], "category_id": pets},
    )

    assert response.status_code == 200, response.json()
    assert only_contract(client)["category_id"] == pets
    assert categories_of(client, ids[2:]) == {
        id_: (pets, "contract") for id_ in ids[2:]
    }


def test_categorizing_a_payment_keeps_a_categorized_contract(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    insurance = category(client, "Versicherungen")
    create(
        client,
        INSURANCE | {"category_id": insurance, "series_ids": [series_of(client, ids)]},
    )

    assign(client, ids[0], category(client, "Tiere"))

    assert only_contract(client)["category_id"] == insurance
    assert categories_of(client, ids[1:]) == {
        id_: (insurance, "contract") for id_ in ids[1:]
    }

    # Handing the payment back gives it the contract's category again.
    assign(client, ids[0], None)
    assert categories_of(client, ids[:1]) == {ids[0]: (insurance, "contract")}


def test_a_newly_linked_series_brings_its_category_to_the_contract(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    other, pets = category(client, "Sonstiges"), category(client, "Tiere")
    add_rule(client, other, "Invented Streaming")
    series_id = series_of(client, ids)
    # The latest categorized payment decides.
    assign(client, ids[-1], pets)
    contract = create(client, INSURANCE)

    contract = change(client, contract, series_ids=[series_id])

    assert contract["category_id"] == pets
    assert set(categories_of(client, ids[:-1]).values()) == {(pets, "contract")}

    # Clearing the category on purpose keeps it cleared.
    contract = change(client, contract, category_id=None)
    assert contract["category_id"] is None
    assert set(categories_of(client, ids[:-1]).values()) == {(other, "rule")}


def test_rule_preview_leaves_contract_payments_alone(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)
    insurance = category(client, "Versicherungen")
    create(
        client,
        INSURANCE | {"category_id": insurance, "series_ids": [series_of(client, ids)]},
    )
    condition = {"field": "counterparty", "operator": "contains", "value": "Streaming"}

    response = client.post(
        "/api/rules/preview",
        json={"category_id": category(client, "Sonstiges"), "conditions": [condition]},
    )

    assert response.status_code == 200, response.json()
    assert response.json()["changed_count"] == 0
