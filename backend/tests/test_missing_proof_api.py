"""The list of transactions, contracts, and series that have no proof yet."""

import logging
from datetime import UTC, date, datetime

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_recurring_api import TODAY, Ledger, confirm

from finance_overview import contracts, recurring
from finance_overview.main import create_app
from finance_overview.statements import TransactionStatus
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.models import DocumentKind, DocumentLink

BASE = "http://127.0.0.1:8000"
DAY = date(2026, 3, 10)


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    schema.upgrade_schema(engine)
    return engine


@pytest.fixture
def client(engine: sa.Engine) -> TestClient:
    # No token vault: the list needs no Paperless connection.
    app = create_app(database=engine)
    app.dependency_overrides[recurring.today] = lambda: TODAY
    app.dependency_overrides[contracts.today] = lambda: TODAY
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


@pytest.fixture
def ledger(engine: sa.Engine) -> Ledger:
    return Ledger(engine)


def new_category(
    client: TestClient,
    name: str,
    *,
    needs_proof: bool = False,
    parent_id: int | None = None,
) -> int:
    response = client.post(
        "/api/categories",
        json={"name": name, "parent_id": parent_id, "needs_proof": needs_proof},
    )
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def categorize(client: TestClient, category_id: int, *ids: int) -> None:
    response = client.put(
        "/api/transactions/category",
        json={"transaction_ids": list(ids), "category_id": category_id},
    )
    assert response.status_code == 200, response.json()


def search(client: TestClient, **criteria: object) -> dict:
    response = client.post("/api/missing-proof/search", json=criteria)
    assert response.status_code == 200, response.json()
    return response.json()


def listed(client: TestClient, **criteria: object) -> list[int]:
    return [item["id"] for item in search(client, **criteria)["items"]]


def attach(
    engine: sa.Engine,
    kind: DocumentKind = DocumentKind.RECEIPT,
    document_id: int = 7,
    **target: int,
) -> int:
    with Session(engine) as session, session.begin():
        link = DocumentLink(
            document_id=document_id,
            kind=kind,
            confirmed_at=datetime(2026, 4, 1, tzinfo=UTC),
            title="Invented receipt",
            **target,
        )
        session.add(link)
        session.flush()
        return link.id


def detach(engine: sa.Engine, link_id: int) -> None:
    with Session(engine) as session, session.begin():
        session.execute(sa.delete(DocumentLink).where(DocumentLink.id == link_id))


def exempt(client: TestClient, transaction_id: int, reason: str = "Invented reason"):
    return client.put(
        f"/api/missing-proof/exemptions/{transaction_id}", json={"reason": reason}
    )


@pytest.fixture
def insurance(client: TestClient) -> int:
    return new_category(client, "Invented insurance", needs_proof=True)


def test_a_category_does_not_need_proof_until_the_user_ticks_it(
    client: TestClient,
) -> None:
    category_id = new_category(client, "Invented repairs")

    categories = client.get("/api/categories").json()
    assert all(c["needs_proof"] is False for c in categories)

    path = f"/api/categories/{category_id}"
    response = client.patch(path, json={"needs_proof": True})

    assert response.status_code == 200, response.json()
    assert response.json()["needs_proof"] is True
    renamed = client.patch(path, json={"name": "Repairs"})
    assert renamed.json()["needs_proof"] is True


def test_nothing_is_listed_while_no_category_needs_proof(
    client: TestClient, ledger: Ledger
) -> None:
    other = new_category(client, "Invented groceries")
    categorize(client, other, ledger.add(DAY, -12000))
    ledger.add(DAY, -13000)

    assert search(client) == {
        "items": [],
        "matching_count": 0,
        "min_amount": "50.00",
    }


def test_an_expense_of_a_category_that_needs_proof_is_listed(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    transaction = ledger.add(DAY, -12000, "Invented Insurer")
    categorize(client, insurance, transaction)

    [item] = search(client)["items"]

    assert item["id"] == transaction
    assert item["amount_minor"] == -12000
    assert item["category"]["category_id"] == insurance


def test_a_transaction_leaves_the_list_when_a_document_is_linked_and_returns(
    client: TestClient, engine: sa.Engine, ledger: Ledger, insurance: int
) -> None:
    transaction = ledger.add(DAY, -12000)
    categorize(client, insurance, transaction)

    link_id = attach(engine, transaction_id=transaction)
    assert listed(client) == []

    detach(engine, link_id)
    assert listed(client) == [transaction]


def test_a_transaction_leaves_the_list_when_marked_and_returns_when_undone(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    transaction = ledger.add(DAY, -12000)
    categorize(client, insurance, transaction)

    response = exempt(client, transaction, "  Paid in cash, no receipt  ")

    assert response.status_code == 200, response.json()
    assert response.json()["reason"] == "Paid in cash, no receipt"
    assert listed(client) == []
    detail = client.get(f"/api/transactions/{transaction}").json()
    assert detail["proof_exemption"]["reason"] == "Paid in cash, no receipt"

    removed = client.delete(f"/api/missing-proof/exemptions/{transaction}")

    assert removed.status_code == 204
    assert listed(client) == [transaction]
    assert (
        client.get(f"/api/transactions/{transaction}").json()["proof_exemption"] is None
    )


def test_marking_changes_the_reason_and_counts_as_a_manual_change(
    client: TestClient, engine: sa.Engine, ledger: Ledger, insurance: int
) -> None:
    transaction = ledger.add(DAY, -12000)
    categorize(client, insurance, transaction)
    with engine.begin() as connection:
        connection.execute(
            sa.text("UPDATE transactions SET changed_manually_at = NULL")
        )

    exempt(client, transaction, "First reason")
    response = exempt(client, transaction, "Second reason")

    assert response.json()["reason"] == "Second reason"
    with engine.connect() as connection:
        changed = connection.execute(
            sa.text("SELECT changed_manually_at FROM transactions WHERE id = :id"),
            {"id": transaction},
        ).scalar_one()
    assert changed is not None


@pytest.mark.parametrize(
    ("reason", "status"),
    [("", 422), ("   ", 422), ("x" * 201, 422), ("line\u0007", 422)],
)
def test_a_mark_needs_a_short_printable_reason(
    client: TestClient, ledger: Ledger, reason: str, status: int
) -> None:
    transaction = ledger.add(DAY, -12000)

    assert exempt(client, transaction, reason).status_code == status


def test_marking_an_unknown_transaction_is_refused(client: TestClient) -> None:
    response = exempt(client, 99)

    assert response.status_code == 404
    assert response.json() == {"detail": "transaction_not_found"}
    removed = client.delete("/api/missing-proof/exemptions/99")
    assert removed.status_code == 404
    assert removed.json() == {"detail": "proof_exemption_not_found"}


def test_pending_entries_transfers_and_income_never_appear(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    expense = ledger.add(DAY, -12000)
    pending = ledger.add(DAY, -12000, status=TransactionStatus.PENDING)
    income = ledger.add(DAY, 12000)
    moved = ledger.add(DAY, -12000)
    categorize(client, insurance, expense, pending, income, moved)
    response = client.post("/api/transfers", json={"transaction_ids": [moved]})
    assert response.status_code == 201, response.json()

    assert listed(client) == [expense]


def test_income_appears_on_request(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    expense = ledger.add(DAY, -12000)
    refund = ledger.add(DAY, 15000)
    categorize(client, insurance, expense, refund)

    assert listed(client, include_income=True) == [refund, expense]


def test_a_subcategory_of_a_category_that_needs_proof_is_included(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    sub = new_category(client, "Invented liability", parent_id=insurance)
    transaction = ledger.add(DAY, -12000)
    categorize(client, sub, transaction)

    assert listed(client) == [transaction]


def test_a_category_filter_includes_its_subcategories_and_others(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    repairs = new_category(client, "Invented repairs")
    roof = new_category(client, "Invented roof", parent_id=repairs)
    insured = ledger.add(DAY, -12000)
    repaired = ledger.add(DAY, -13000)
    categorize(client, insurance, insured)
    categorize(client, roof, repaired)

    assert listed(client) == [insured]
    assert listed(client, category_id=repairs) == [repaired]
    assert listed(client, category_id=roof) == [repaired]


def test_the_minimum_amount_is_inclusive_in_minor_units(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    below = ledger.add(DAY, -4999)
    exactly = ledger.add(DAY, -5000)
    categorize(client, insurance, below, exactly)

    assert listed(client) == [exactly]
    assert listed(client, min_amount="49.99") == [exactly, below]
    assert listed(client, min_amount="50.01") == []
    assert listed(client, min_amount="0") == [exactly, below]


def test_the_minimum_applies_in_the_currency_of_each_transaction(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    euros = ledger.add(DAY, -5000)
    yen = ledger.add(DAY, -50, currency="JPY")
    too_few_yen = ledger.add(DAY, -49, currency="JPY")
    dinar = ledger.add(DAY, -50000, currency="KWD")
    categorize(client, insurance, euros, yen, too_few_yen, dinar)

    assert set(listed(client)) == {euros, yen, dinar}
    # A fraction that a currency cannot pay rounds up for it.
    assert set(listed(client, min_amount="49.50")) == {euros, yen, dinar}


def test_the_configured_minimum_is_the_default(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    small = ledger.add(DAY, -2000)
    categorize(client, insurance, small)
    assert client.get("/api/missing-proof/settings").json() == {"min_amount": "50.00"}

    response = client.put("/api/missing-proof/settings", json={"min_amount": "20"})

    assert response.status_code == 200, response.json()
    assert response.json() == {"min_amount": "20.00"}
    assert search(client)["min_amount"] == "20.00"
    assert listed(client) == [small]


@pytest.mark.parametrize(
    "amount", ["-1", "1,50", "abc", "", "1.234", "1e3", "1" * 20, 50]
)
def test_an_invalid_minimum_is_refused(client: TestClient, amount: object) -> None:
    assert (
        client.put(
            "/api/missing-proof/settings", json={"min_amount": amount}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/missing-proof/search", json={"min_amount": amount}
        ).status_code
        == 422
    )


def test_filters_by_account_and_period_combine(
    client: TestClient, engine: sa.Engine, ledger: Ledger, insurance: int
) -> None:
    other = Ledger(engine)
    early = ledger.add(date(2025, 12, 31), -12000)
    inside = ledger.add(date(2026, 1, 1), -12000)
    last_day = ledger.add(date(2026, 12, 31), -12000)
    elsewhere = other.add(date(2026, 6, 1), -12000)
    categorize(client, insurance, early, inside, last_day, elsewhere)

    year = {"booked_from": "2026-01-01", "booked_to": "2026-12-31"}
    assert set(listed(client, **year)) == {inside, last_day, elsewhere}
    assert set(listed(client, **year, account_ids=[ledger.account_id])) == {
        inside,
        last_day,
    }
    assert listed(client, account_ids=[other.account_id]) == [elsewhere]


def test_sorted_by_size_by_default_and_by_date_on_request(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    small = ledger.add(date(2026, 1, 1), -6000)
    large = ledger.add(date(2026, 2, 1), -90000)
    middle = ledger.add(date(2026, 3, 1), -12000)
    categorize(client, insurance, small, large, middle)

    assert listed(client) == [large, middle, small]
    assert listed(client, order="ascending") == [small, middle, large]
    assert listed(client, sort="booking_date") == [middle, large, small]


def test_pages_and_the_count_cover_everything_that_matches(
    client: TestClient, ledger: Ledger, insurance: int
) -> None:
    ids = [ledger.add(DAY, -10000 - i) for i in range(5)]
    categorize(client, insurance, *ids)

    first = search(client, page_size=2)
    third = search(client, page_size=2, page=3)

    assert first["matching_count"] == 5
    assert [item["id"] for item in first["items"]] == [ids[4], ids[3]]
    assert [item["id"] for item in third["items"]] == [ids[0]]


@pytest.mark.parametrize(
    "criteria",
    [
        {"booked_from": "2026-02-01", "booked_to": "2026-01-01"},
        {"page": 0},
        {"page_size": 101},
        {"sort": "counterparty"},
        {"unknown": True},
        {"category_id": 0},
    ],
)
def test_invalid_searches_are_refused(client: TestClient, criteria: dict) -> None:
    response = client.post("/api/missing-proof/search", json=criteria)

    assert response.status_code == 422


def test_a_document_of_the_series_or_its_contract_covers_its_payments(
    client: TestClient, engine: sa.Engine, ledger: Ledger, insurance: int
) -> None:
    payments = ledger.monthly(4, -12000)
    categorize(client, insurance, *payments)
    series_id = confirm(client, payments).json()["id"]
    contract = client.post(
        "/api/contracts", json={"name": "Invented policy", "series_ids": [series_id]}
    ).json()["id"]
    assert set(listed(client)) == set(payments)

    link_id = attach(engine, series_id=series_id)
    assert listed(client) == []
    detach(engine, link_id)

    attach(engine, contract_id=contract)
    assert listed(client) == []


def test_the_list_works_and_logs_nothing_private(
    client: TestClient, ledger: Ledger, insurance: int, caplog: pytest.LogCaptureFixture
) -> None:
    transaction = ledger.add(DAY, -12345, "Invented Insurer")
    categorize(client, insurance, transaction)
    caplog.set_level(logging.DEBUG)

    search(client)
    exempt(client, transaction, "Invented secret reason")

    for private in ("123.45", "12345", "Invented Insurer", "Invented secret reason"):
        assert private not in caplog.text


def obligations(client: TestClient) -> dict:
    response = client.get("/api/missing-proof/obligations")
    assert response.status_code == 200, response.json()
    return response.json()


def test_contracts_and_active_series_without_a_contract_document_are_listed(
    client: TestClient, ledger: Ledger
) -> None:
    series_id = confirm(client, ledger.monthly(4, name="Invented Streaming")).json()[
        "id"
    ]
    contract = client.post(
        "/api/contracts", json={"name": "Invented gym", "provider": "Invented Gym"}
    ).json()["id"]

    found = obligations(client)

    assert [c["id"] for c in found["contracts"]] == [contract]
    assert found["contracts"][0]["name"] == "Invented gym"
    assert found["contracts"][0]["provider"] == "Invented Gym"
    assert [s["id"] for s in found["series"]] == [series_id]
    assert found["series"][0]["name"] == "Invented Streaming"
    assert found["series"][0]["interval"] == "monthly"


def test_a_series_and_its_contract_appear_once_and_go_with_a_contract_document(
    client: TestClient, engine: sa.Engine, ledger: Ledger
) -> None:
    series_id = confirm(client, ledger.monthly(4)).json()["id"]
    contract = client.post(
        "/api/contracts", json={"name": "Invented policy", "series_ids": [series_id]}
    ).json()["id"]

    found = obligations(client)
    assert [c["id"] for c in found["contracts"]] == [contract]
    assert found["contracts"][0]["series_ids"] == [series_id]
    assert found["series"] == []

    # A receipt is no contract document.
    attach(engine, DocumentKind.RECEIPT, contract_id=contract)
    assert [c["id"] for c in obligations(client)["contracts"]] == [contract]

    link_id = attach(engine, DocumentKind.CONTRACT, series_id=series_id)
    assert obligations(client) == {"contracts": [], "series": []}
    detach(engine, link_id)

    attach(engine, DocumentKind.CONTRACT, document_id=8, contract_id=contract)
    assert obligations(client) == {"contracts": [], "series": []}


def test_ended_series_rejected_series_and_ended_contracts_are_left_out(
    client: TestClient, ledger: Ledger
) -> None:
    ended = confirm(client, ledger.monthly(4, name="Invented Old")).json()["id"]
    response = client.patch(f"/api/recurring/series/{ended}", json={"ended": True})
    assert response.status_code == 200, response.json()
    rejected = ledger.monthly(4, -500, name="Invented Rejected")
    assert (
        client.post("/api/recurring/rejections", json={"transaction_ids": rejected})
    ).status_code == 204
    cancelled = client.post(
        "/api/contracts",
        json={
            "name": "Invented cancelled",
            "status": "cancelled",
            "cancelled_on": "2026-06-01",
        },
    )
    assert cancelled.status_code == 201, cancelled.json()
    finished = client.post(
        "/api/contracts", json={"name": "Invented ended", "status": "ended"}
    )
    assert finished.status_code == 201, finished.json()

    found = obligations(client)

    assert [c["id"] for c in found["contracts"]] == [cancelled.json()["id"]]
    assert found["series"] == []


def test_removing_a_transaction_removes_its_mark(
    client: TestClient, engine: sa.Engine, ledger: Ledger
) -> None:
    transaction = ledger.add(DAY, -12000)
    exempt(client, transaction)

    with engine.begin() as connection:
        connection.execute(sa.text("DELETE FROM transactions"))
        count = connection.execute(sa.text("SELECT COUNT(*) FROM proof_exemptions"))
        assert count.scalar_one() == 0
