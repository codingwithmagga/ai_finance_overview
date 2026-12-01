"""What the imports of each account cover, from file to API."""

from datetime import date

import pytest
import sqlalchemy as sa
from camt_documents import archive, document, report
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from test_imports_api import (
    BAKERY,
    BOOKS,
    FUEL,
    PENDING,
    RENT,
    SALARY,
    new_account,
    run_import,
    statement,
    undo,
)

from finance_overview import demo
from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    upgrade_schema(engine)
    return engine


@pytest.fixture
def client(engine: sa.Engine) -> TestClient:
    base = "http://127.0.0.1:8000"
    return TestClient(
        create_app(database=engine), base_url=base, headers={"Origin": base}
    )


def coverage(client: TestClient) -> list[dict]:
    response = client.get("/api/accounts/coverage")
    assert response.status_code == 200, response.json()
    return response.json()


def span(start: int, end: int) -> dict:
    return {"start": f"2026-01-{start:02d}", "end": f"2026-01-{end:02d}"}


@pytest.fixture
def account(client: TestClient) -> int:
    return new_account(client)


def test_account_without_imports_covers_nothing(
    client: TestClient, account: int
) -> None:
    assert coverage(client) == [
        {"account_id": account, "last_imported_at": None, "periods": [], "gaps": []}
    ]


def test_stated_period_counts_beyond_the_booking_dates(
    client: TestClient, account: int
) -> None:
    imported = run_import(client, statement(RENT, period=(1, 31)), account)

    (view,) = coverage(client)
    assert view["periods"] == [span(1, 31)]
    assert view["last_imported_at"] == imported["imported_at"]


def test_booking_dates_stand_in_for_a_missing_period(
    client: TestClient, account: int
) -> None:
    # The pending entry on day 6 says nothing about what is booked.
    run_import(client, statement(RENT, BAKERY, PENDING), account)

    assert coverage(client)[0]["periods"] == [span(1, 3)]


def test_time_between_imports_is_a_gap(client: TestClient, account: int) -> None:
    run_import(client, statement(RENT, SALARY), account)
    run_import(client, statement(BOOKS, FUEL), account)

    (view,) = coverage(client)
    assert view["periods"] == [span(1, 2), span(4, 5)]
    assert view["gaps"] == [span(3, 3)]


def test_transaction_already_present_still_counts_for_the_later_import(
    client: TestClient, account: int
) -> None:
    first = run_import(client, statement(RENT), account)
    run_import(client, statement(RENT, BAKERY), account)

    undo(client, first["id"])

    assert coverage(client)[0]["periods"] == [span(1, 3)]


def test_one_upload_covers_one_period(client: TestClient, account: int) -> None:
    # Reports of one export: the days between them were asked for, too.
    data = archive(document(report(RENT)), document(report(FUEL)))

    run_import(client, data, account)

    assert coverage(client)[0]["periods"] == [span(1, 5)]


def test_stated_and_derived_periods_of_an_upload_are_combined(
    client: TestClient, account: int
) -> None:
    data = document(report(RENT, period=(1, 2)), report(FUEL))

    run_import(client, data, account)

    assert coverage(client)[0]["periods"] == [span(1, 5)]


def test_import_of_pending_entries_only_covers_nothing(
    client: TestClient, account: int
) -> None:
    imported = run_import(client, statement(PENDING), account)

    (view,) = coverage(client)
    assert view["periods"] == []
    assert view["last_imported_at"] == imported["imported_at"]


def test_undo_removes_the_covered_period(client: TestClient, account: int) -> None:
    imported = run_import(client, statement(RENT, period=(1, 31)), account)

    undo(client, imported["id"])

    assert coverage(client)[0]["periods"] == []


def test_accounts_are_covered_separately(client: TestClient, account: int) -> None:
    other = new_account(client, "Other")
    run_import(client, statement(RENT, iban=None), other)

    views = coverage(client)

    assert [view["account_id"] for view in views] == [account, other]
    assert [view["periods"] for view in views] == [[], [span(1, 1)]]


def test_demo_data_covers_its_booking_dates(
    client: TestClient, engine: sa.Engine
) -> None:
    today = date(2026, 3, 15)
    demo.fill_if_empty(engine, today)

    for view in coverage(client):
        (covered,) = view["periods"]
        assert covered["start"] < "2025-03-01" < covered["end"] <= today.isoformat()
        assert view["gaps"] == []
