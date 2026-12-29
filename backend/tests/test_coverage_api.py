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

from finance_overview import accounts, demo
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
        {
            "account_id": account,
            "last_imported_at": None,
            "periods": [],
            "gaps": [],
            "confirmed_empty": [],
        }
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


def confirm_empty(client: TestClient, account: int, start: int, end: int):
    return client.post(f"/api/accounts/{account}/empty-periods", json=span(start, end))


@pytest.fixture
def gap(client: TestClient, account: int) -> None:
    """Days 2 to 4 lie between two imports."""
    run_import(client, statement(RENT), account)
    run_import(client, statement(FUEL), account)


@pytest.mark.usefixtures("gap")
def test_confirmed_empty_gap_counts_as_covered(
    client: TestClient, account: int
) -> None:
    response = confirm_empty(client, account, 2, 4)

    assert response.status_code == 201, response.json()
    created = response.json()
    assert created == {"id": created["id"], **span(2, 4)}
    (view,) = coverage(client)
    assert view["periods"] == [span(1, 5)]
    assert view["gaps"] == []
    assert view["confirmed_empty"] == [created]


@pytest.mark.usefixtures("gap")
def test_part_of_a_gap_can_be_confirmed(client: TestClient, account: int) -> None:
    confirm_empty(client, account, 2, 2)

    (view,) = coverage(client)
    assert view["periods"] == [span(1, 2), span(5, 5)]
    assert view["gaps"] == [span(3, 4)]


@pytest.mark.usefixtures("gap")
@pytest.mark.parametrize(("start", "end"), [(1, 2), (4, 5), (1, 5), (6, 9)])
def test_imported_days_cannot_be_confirmed_as_empty(
    client: TestClient, account: int, start: int, end: int
) -> None:
    response = confirm_empty(client, account, start, end)

    assert response.status_code == 409
    assert response.json() == {"detail": "not_a_gap"}
    assert coverage(client)[0]["confirmed_empty"] == []


@pytest.mark.usefixtures("gap")
def test_confirmed_period_cannot_be_confirmed_again(
    client: TestClient, account: int
) -> None:
    confirm_empty(client, account, 2, 4)

    assert confirm_empty(client, account, 3, 3).status_code == 409


@pytest.mark.usefixtures("gap")
def test_period_must_not_end_before_it_starts(client: TestClient, account: int) -> None:
    assert confirm_empty(client, account, 4, 2).status_code == 422


@pytest.mark.usefixtures("gap")
@pytest.mark.parametrize(
    "body",
    [
        {"start": "2026-01-02"},
        {"start": "2026-01-02", "end": "2026-01-03", "extra": 1},
        {"start": "invented", "end": "2026-01-03"},
    ],
)
def test_invalid_period_is_rejected(
    client: TestClient, account: int, body: dict
) -> None:
    response = client.post(f"/api/accounts/{account}/empty-periods", json=body)

    assert response.status_code == 422


def test_gap_of_an_unknown_account_cannot_be_confirmed(client: TestClient) -> None:
    response = confirm_empty(client, 99, 2, 4)

    assert response.status_code == 404
    assert response.json() == {"detail": "account_not_found"}


@pytest.mark.usefixtures("gap")
def test_withdrawn_confirmation_reopens_the_gap(
    client: TestClient, account: int
) -> None:
    created = confirm_empty(client, account, 2, 4).json()

    response = client.delete(f"/api/accounts/empty-periods/{created['id']}")

    assert response.status_code == 204
    (view,) = coverage(client)
    assert view["gaps"] == [span(2, 4)]
    assert view["confirmed_empty"] == []


def test_unknown_confirmation_cannot_be_withdrawn(client: TestClient) -> None:
    response = client.delete("/api/accounts/empty-periods/99")

    assert response.status_code == 404
    assert response.json() == {"detail": "empty_period_not_found"}


@pytest.mark.usefixtures("gap")
def test_confirmation_survives_later_imports(client: TestClient, account: int) -> None:
    created = confirm_empty(client, account, 2, 4).json()

    run_import(client, statement(BAKERY), account)

    (view,) = coverage(client)
    assert view["periods"] == [span(1, 5)]
    assert view["confirmed_empty"] == [created]


def state_current(client: TestClient, account: int, until: str):
    return client.post(f"/api/accounts/{account}/current-until", json={"until": until})


def set_today(client: TestClient, day: date) -> None:
    client.app.dependency_overrides[accounts.today] = lambda: day


def test_account_can_be_stated_as_current_after_its_last_import(
    client: TestClient, account: int
) -> None:
    run_import(client, statement(RENT, BAKERY), account)

    response = state_current(client, account, "2026-01-31")

    assert response.status_code == 201, response.json()
    created = response.json()
    assert created == {"id": created["id"], **span(4, 31)}
    (view,) = coverage(client)
    assert view["periods"] == [span(1, 31)]
    assert view["confirmed_empty"] == [created]


def test_stated_day_can_be_moved_on_and_withdrawn(
    client: TestClient, account: int
) -> None:
    run_import(client, statement(RENT), account)
    state_current(client, account, "2026-01-10")

    later = state_current(client, account, "2026-01-20").json()

    assert later == {"id": later["id"], **span(11, 20)}
    client.delete(f"/api/accounts/empty-periods/{later['id']}")
    assert coverage(client)[0]["periods"] == [span(1, 10)]


@pytest.mark.usefixtures("gap")
def test_stating_an_account_as_current_leaves_its_gaps_open(
    client: TestClient, account: int
) -> None:
    state_current(client, account, "2026-01-31")

    (view,) = coverage(client)
    assert view["periods"] == [span(1, 1), span(5, 31)]
    assert view["gaps"] == [span(2, 4)]


def test_import_after_the_stated_day_leaves_a_gap_only_from_there(
    client: TestClient, account: int
) -> None:
    run_import(client, statement(RENT), account)
    state_current(client, account, "2026-01-02")

    run_import(client, statement(FUEL), account)

    assert coverage(client)[0]["gaps"] == [span(3, 4)]


@pytest.mark.parametrize("until", ["2026-01-02", "2026-01-03"])
def test_covered_day_cannot_be_stated_as_current(
    client: TestClient, account: int, until: str
) -> None:
    run_import(client, statement(RENT, BAKERY), account)

    response = state_current(client, account, until)

    assert response.status_code == 409
    assert response.json() == {"detail": "already_covered"}


def test_only_finished_days_can_be_stated_as_current(
    client: TestClient, account: int
) -> None:
    run_import(client, statement(RENT), account)
    set_today(client, date(2026, 1, 20))

    response = state_current(client, account, "2026-01-20")

    assert response.status_code == 409
    assert response.json() == {"detail": "day_not_over"}
    assert state_current(client, account, "2026-01-19").status_code == 201


def test_account_without_covered_days_cannot_be_stated_as_current(
    client: TestClient, account: int
) -> None:
    response = state_current(client, account, "2026-01-31")

    assert response.status_code == 409
    assert response.json() == {"detail": "nothing_covered"}


def test_unknown_account_cannot_be_stated_as_current(client: TestClient) -> None:
    response = state_current(client, 99, "2026-01-31")

    assert response.status_code == 404
    assert response.json() == {"detail": "account_not_found"}


def test_demo_data_covers_its_booking_dates(
    client: TestClient, engine: sa.Engine
) -> None:
    today = date(2026, 3, 15)
    demo.fill_if_empty(engine, today)

    for view in coverage(client):
        (covered,) = view["periods"]
        assert covered["start"] < "2025-03-01" < covered["end"] <= today.isoformat()
        assert view["gaps"] == []
