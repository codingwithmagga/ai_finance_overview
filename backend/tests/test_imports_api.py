"""From an uploaded file to the encrypted database and back."""

import base64
import threading
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor

import pytest
import sqlalchemy as sa
from camt_documents import OWN_IBAN, archive, document, entry, report
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.models import (
    ImportBatch,
    Transaction,
    TransactionSighting,
    current_transactions,
)
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
OTHER_IBAN = "DE00000000000000000099"
FILE_NAME = "invented-statement"

RENT = entry("950.00", day=1, name="Hausverwaltung Muster", reference="R-RENT")
SALARY = entry(
    "2850.00", "CRDT", day=2, name="Beispiel AG", purpose="Gehalt", reference="R-PAY"
)
BAKERY = entry("4.20", day=3, name="Bäckerei Körnchen")
BOOKS = entry("19.90", day=4, name="Buchladen Eselsohr")
FUEL = entry("60.00", day=5, name="Tankstelle Nord")
PENDING = entry("23.50", day=6, name="Café Müßiggang", pending=True)


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    upgrade_schema(engine)
    return engine


@pytest.fixture
def client(engine: sa.Engine) -> TestClient:
    return TestClient(
        create_app(database=engine), base_url=BASE, headers={"Origin": BASE}
    )


@pytest.fixture
def account(client: TestClient) -> int:
    return new_account(client)


def new_account(client: TestClient, name: str = "Invented account") -> int:
    response = client.post("/api/accounts", json={"name": name, "type": "checking"})
    return response.json()["id"]


def statement(*entries: str, **options: object) -> bytes:
    return document(report(*entries, **options))


def upload(data: bytes, account_id: int | None = None, **extra: object) -> dict:
    return {
        "file_name": FILE_NAME,
        "content": base64.b64encode(data).decode(),
        "account_id": account_id,
    } | extra


def preview(client: TestClient, data: bytes, account_id: int | None = None) -> dict:
    response = client.post("/api/imports/preview", json=upload(data, account_id))
    assert response.status_code == 200, response.json()
    return response.json()


def confirm(
    client: TestClient,
    data: bytes,
    account_id: int,
    token: str,
    decisions: Sequence[dict] = (),
):
    body = upload(data, account_id, token=token, decisions=list(decisions))
    return client.post("/api/imports", json=body)


def run_import(
    client: TestClient,
    data: bytes,
    account_id: int,
    decisions: Sequence[dict] = (),
) -> dict:
    token = preview(client, data, account_id)["token"]
    response = confirm(client, data, account_id, token, decisions)
    assert response.status_code == 201, response.json()
    return response.json()


def undo(client: TestClient, import_id: int, **params: object):
    return client.delete(f"/api/imports/{import_id}", params=params)


def stored(engine: sa.Engine) -> list[tuple[str, int]]:
    """Counterparty and amount of all transactions that currently count."""
    query = (
        sa.select(Transaction.counterparty_name, Transaction.amount_minor)
        .where(current_transactions())
        .order_by(
            # Pending entries may have no booking date.
            sa.func.coalesce(Transaction.booking_date, Transaction.value_date),
            Transaction.id,
        )
    )
    with Session(engine) as session:
        return [tuple(row) for row in session.execute(query)]


def names(engine: sa.Engine) -> list[str]:
    return [name for name, _ in stored(engine)]


def snapshot(engine: sa.Engine) -> list[list[tuple]]:
    with engine.connect() as connection:
        return [
            [tuple(row) for row in connection.execute(sa.select(table))]
            for table in (
                ImportBatch.__table__,
                Transaction.__table__,
                TransactionSighting.__table__,
            )
        ]


def counts(result: dict) -> tuple[int, int, int, int]:
    found = result["counts"]
    return tuple(found[key] for key in ("new", "present", "uncertain", "pending"))


# --- Preview and confirmation ----------------------------------------------


def test_preview_stores_nothing(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    result = preview(client, statement(RENT, SALARY, PENDING), account)

    assert counts(result) == (2, 0, 0, 1)
    assert result["account_id"] == account
    assert result["has_changes"] is True
    assert snapshot(engine) == [[], [], []]


def test_preview_shows_every_entry(client: TestClient, account: int) -> None:
    result = preview(client, statement(RENT, PENDING), account)

    assert result["entries"][0] == {
        "position": 0,
        "classification": "new",
        "match": None,
        "candidates": [],
        "transaction": {
            "amount_minor": -95000,
            "currency": "EUR",
            "currency_exponent": 2,
            "booking_date": "2026-01-01",
            "value_date": None,
            "purchase_date": None,
            "original_amount_minor": None,
            "original_currency": None,
            "original_currency_exponent": None,
            "counterparty_name": "Hausverwaltung Muster",
            "counterparty_iban": None,
            "purpose": "Kartenzahlung",
        },
    }
    assert result["entries"][1]["classification"] == "pending"


@pytest.mark.parametrize(
    ("currency", "amount", "minor", "exponent"),
    [("JPY", "1500", -1500, 0), ("KWD", "1.234", -1234, 3)],
)
def test_amounts_come_with_the_decimal_places_of_their_currency(
    client: TestClient,
    account: int,
    currency: str,
    amount: str,
    minor: int,
    exponent: int,
) -> None:
    result = preview(client, statement(entry(amount, currency=currency)), account)

    transaction = result["entries"][0]["transaction"]
    assert transaction["amount_minor"] == minor
    assert transaction["currency_exponent"] == exponent


def test_confirmed_import_is_stored(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    created = run_import(client, statement(RENT, SALARY), account)

    assert created["account_id"] == account
    assert created["source_name"] == FILE_NAME
    assert created["source_format"] == "camt.052"
    assert created["transaction_count"] == 2
    assert client.get("/api/imports").json() == [created]
    assert stored(engine) == [
        ("Hausverwaltung Muster", -95000),
        ("Beispiel AG", 285000),
    ]


def test_all_stated_details_are_stored(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(entry("1.00", reversal=True)), account)

    with Session(engine) as session:
        (saved,) = session.scalars(sa.select(Transaction))
        assert saved.reversal is True
        assert saved.source_position == 0


def test_latest_import_is_listed_first(client: TestClient, account: int) -> None:
    first = run_import(client, statement(RENT), account)
    second = run_import(client, statement(SALARY), account)

    assert [one["id"] for one in client.get("/api/imports").json()] == [
        second["id"],
        first["id"],
    ]


# --- Duplicates ------------------------------------------------------------


@pytest.mark.parametrize(
    "data",
    [
        statement(RENT, BAKERY, BAKERY),
        statement(RENT, BAKERY, BAKERY, PENDING, PENDING),
        statement(BAKERY, iban=None),
    ],
)
def test_importing_the_same_file_twice_changes_nothing(
    client: TestClient, engine: sa.Engine, account: int, data: bytes
) -> None:
    run_import(client, data, account)
    before = snapshot(engine)

    again = preview(client, data, account)
    response = confirm(client, data, account, again["token"])

    assert counts(again)[:1] == (0,)
    assert again["has_changes"] is False
    assert response.status_code == 409
    assert response.json() == {"detail": "nothing_to_import"}
    assert snapshot(engine) == before


def test_overlapping_files_add_nothing_twice(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(RENT, SALARY, BAKERY), account)
    overlap = statement(SALARY, BAKERY, BOOKS)

    assert counts(preview(client, overlap, account)) == (1, 2, 0, 0)
    created = run_import(client, overlap, account)

    assert created["transaction_count"] == 1
    assert names(engine) == [
        "Hausverwaltung Muster",
        "Beispiel AG",
        "Bäckerei Körnchen",
        "Buchladen Eselsohr",
    ]


def test_two_identical_purchases_on_one_day_both_remain(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(BAKERY, BAKERY), account)

    assert names(engine) == ["Bäckerei Körnchen"] * 2


def test_later_identical_purchase_is_added_once(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(BAKERY, BAKERY), account)

    run_import(client, statement(BAKERY, BAKERY, BAKERY), account)

    assert names(engine) == ["Bäckerei Körnchen"] * 3


def test_identical_purchases_across_two_reports_of_an_upload_remain(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    data = archive(statement(BAKERY), statement(BAKERY))

    run_import(client, data, account)

    assert len(names(engine)) == 2


def test_accounts_do_not_share_duplicates(client: TestClient, account: int) -> None:
    run_import(client, statement(BAKERY, iban=None), account)
    other = new_account(client, "Other")

    assert counts(preview(client, statement(BAKERY, iban=None), other))[0] == 1


# --- Uncertain matches -----------------------------------------------------

# The same purchase, worded differently.
REWORDED = entry("19.90", day=4, name="BUCHLADEN ESELSOHR SAGT DANKE")


def uncertain_preview(client: TestClient, account: int) -> dict:
    run_import(client, statement(BOOKS), account)
    return preview(client, statement(REWORDED), account)


def test_uncertain_match_names_its_candidates(client: TestClient, account: int) -> None:
    result = uncertain_preview(client, account)

    assert counts(result) == (0, 0, 1, 0)
    (candidate,) = result["entries"][0]["candidates"]
    assert candidate["transaction"]["counterparty_name"] == "Buchladen Eselsohr"
    assert result["has_changes"] is True


@pytest.mark.parametrize(
    "decisions",
    [
        [],
        [{"position": 0, "same_as": 999}],
        [{"position": 1, "same_as": None}],
        [{"position": 0, "same_as": None}, {"position": 0, "same_as": None}],
        [{"position": 0, "same_as": None}, {"position": 1, "same_as": None}],
    ],
)
def test_uncertain_matches_need_exactly_one_valid_decision(
    client: TestClient, engine: sa.Engine, account: int, decisions: list
) -> None:
    token = uncertain_preview(client, account)["token"]
    before = snapshot(engine)

    response = confirm(client, statement(REWORDED), account, token, decisions)

    assert response.status_code == 422
    assert response.json() == {"detail": "invalid_decisions"}
    assert snapshot(engine) == before


def test_one_transaction_cannot_be_two_entries(
    client: TestClient, account: int
) -> None:
    run_import(client, statement(BOOKS), account)
    data = statement(REWORDED, REWORDED)
    result = preview(client, data, account)
    same = result["entries"][0]["candidates"][0]["id"]
    decisions = [{"position": 0, "same_as": same}, {"position": 1, "same_as": same}]

    response = confirm(client, data, account, result["token"], decisions)

    assert response.status_code == 422


def test_uncertain_entry_declared_new_is_added(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    uncertain_preview(client, account)

    run_import(client, statement(REWORDED), account, [{"position": 0, "same_as": None}])

    assert len(names(engine)) == 2
    assert counts(preview(client, statement(REWORDED), account)) == (0, 1, 0, 0)


def test_uncertain_entry_declared_same_is_not_added_and_not_asked_again(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    result = uncertain_preview(client, account)
    same = result["entries"][0]["candidates"][0]["id"]

    created = run_import(
        client, statement(REWORDED), account, [{"position": 0, "same_as": same}]
    )

    assert created["transaction_count"] == 0
    assert names(engine) == ["Buchladen Eselsohr"]
    for data in (statement(REWORDED), statement(BOOKS)):
        again = preview(client, data, account)
        assert counts(again) == (0, 1, 0, 0)
        assert again["entries"][0]["match"]["id"] == same


# --- Pending ---------------------------------------------------------------


def test_booked_entry_replaces_the_pending_one(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(RENT, PENDING), account)
    assert names(engine) == ["Hausverwaltung Muster", "Café Müßiggang"]
    booked = entry("23.50", day=7, name="Café Müßiggang")

    result = preview(client, statement(RENT, booked), account)
    run_import(client, statement(RENT, booked), account)

    assert counts(result) == (1, 1, 0, 0)
    assert result["replaced_pending"] == 1
    assert stored(engine) == [
        ("Hausverwaltung Muster", -95000),
        ("Café Müßiggang", -2350),
    ]
    with Session(engine) as session:
        statuses = session.scalars(
            sa.select(Transaction.status).where(current_transactions())
        )
        assert set(statuses) == {"booked"}


def test_import_without_new_entries_still_removes_pending_ones(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(RENT, PENDING), account)

    run_import(client, statement(RENT), account)

    assert names(engine) == ["Hausverwaltung Muster"]
    listed = client.get("/api/imports").json()
    assert [one["transaction_count"] for one in listed] == [0, 1]


def test_pending_entries_of_other_accounts_stay(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(PENDING), account)

    run_import(client, statement(RENT, iban=None), new_account(client, "Other"))

    assert "Café Müßiggang" in names(engine)


def test_undo_brings_replaced_pending_entries_back(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(RENT, PENDING), account)
    before = stored(engine)
    later = run_import(client, statement(RENT, BOOKS), account)

    assert undo(client, later["id"]).status_code == 204

    assert stored(engine) == before


# --- Balances --------------------------------------------------------------


def test_matching_balances_are_verified(client: TestClient, account: int) -> None:
    data = statement(RENT, SALARY, PENDING, opening="100.00", closing="2000.00")

    result = preview(client, data, account)

    assert result["balances"] == [
        {
            "report": 1,
            "status": "verified",
            "currency": "EUR",
            "currency_exponent": 2,
            "difference_minor": 0,
        }
    ]


@pytest.mark.parametrize(
    "balances",
    [{}, {"opening": "100.00"}, {"closing": "100.00"}],
)
def test_missing_balances_are_not_verifiable(
    client: TestClient, account: int, balances: dict
) -> None:
    result = preview(client, statement(RENT, **balances), account)

    assert result["balances"] == [
        {
            "report": 1,
            "status": "not_verifiable",
            "currency": None,
            "currency_exponent": None,
            "difference_minor": None,
        }
    ]
    run_import(client, statement(RENT, **balances), account)


@pytest.mark.parametrize(
    "data",
    [
        statement(entry("1.00", currency="USD"), opening="100.00", closing="99.00"),
        statement(RENT, opening="1000.00", closing="50.00", closing_currency="USD"),
    ],
)
def test_balances_are_not_added_up_across_currencies(
    client: TestClient, account: int, data: bytes
) -> None:
    (balance,) = preview(client, data, account)["balances"]

    assert balance["status"] == "not_verifiable"


def test_balance_mismatch_prevents_the_import(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    data = statement(RENT, opening="1000.00", closing="60.00")

    result = preview(client, data, account)
    response = confirm(client, data, account, result["token"])

    assert result["balances"][0]["status"] == "mismatch"
    assert result["balances"][0]["difference_minor"] == 1000
    assert response.status_code == 409
    assert response.json() == {"detail": "balance_mismatch"}
    assert snapshot(engine) == [[], [], []]


def test_every_report_is_checked(client: TestClient, account: int) -> None:
    data = archive(
        statement(RENT, opening="1000.00", closing="50.00"),
        statement(BOOKS, opening="50.00", closing="50.00"),
    )

    result = preview(client, data, account)

    assert [one["status"] for one in result["balances"]] == ["verified", "mismatch"]


# --- Accounts --------------------------------------------------------------


def test_account_is_detected_by_iban_after_the_first_import(
    client: TestClient, account: int
) -> None:
    run_import(client, statement(RENT), account)

    result = preview(client, statement(SALARY))

    assert result["account_id"] == account


@pytest.mark.parametrize("data", [statement(RENT), statement(RENT, iban=None)])
def test_unknown_account_has_to_be_selected(
    client: TestClient, account: int, data: bytes
) -> None:
    response = client.post("/api/imports/preview", json=upload(data))

    assert response.status_code == 409
    assert response.json() == {"detail": "account_required"}


def test_undo_forgets_the_account_assignment(client: TestClient, account: int) -> None:
    created = run_import(client, statement(RENT), account)
    undo(client, created["id"])

    response = client.post("/api/imports/preview", json=upload(statement(RENT)))

    assert response.status_code == 409


def test_first_import_without_new_entries_remembers_the_iban(
    client: TestClient, account: int
) -> None:
    run_import(client, statement(RENT, iban=None), account)

    run_import(client, statement(RENT), account)

    assert preview(client, statement(SALARY))["account_id"] == account


@pytest.mark.parametrize(
    ("target", "iban"),
    [("linked", OTHER_IBAN), ("other", OWN_IBAN)],
)
def test_file_of_another_account_is_refused(
    client: TestClient, account: int, target: str, iban: str
) -> None:
    run_import(client, statement(RENT), account)
    chosen = account if target == "linked" else new_account(client, "Other")

    response = client.post(
        "/api/imports/preview", json=upload(statement(SALARY, iban=iban), chosen)
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "account_mismatch"}


@pytest.mark.parametrize("second", [OTHER_IBAN, None])
def test_file_with_several_accounts_is_refused(
    client: TestClient, account: int, second: str | None
) -> None:
    data = archive(statement(RENT), statement(BOOKS, iban=second))

    response = client.post("/api/imports/preview", json=upload(data, account))

    assert response.status_code == 422
    assert response.json() == {"detail": "several_accounts"}


def test_unknown_account_is_reported(client: TestClient) -> None:
    response = client.post("/api/imports/preview", json=upload(statement(RENT), 999))

    assert response.status_code == 404
    assert response.json() == {"detail": "account_not_found"}


# --- All or nothing --------------------------------------------------------


def test_failed_confirmation_leaves_the_database_unchanged(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(RENT, PENDING), account)
    data = statement(RENT, SALARY, BOOKS, FUEL)
    token = preview(client, data, account)["token"]
    before = snapshot(engine)
    with engine.begin() as connection:
        # The last insert fails after the batch and other rows were written.
        connection.exec_driver_sql(
            "CREATE TRIGGER fail BEFORE INSERT ON transactions "
            "WHEN NEW.counterparty_name = 'Tankstelle Nord' "
            "BEGIN SELECT RAISE(ABORT, 'invented failure'); END"
        )

    response = confirm(client, data, account, token)

    assert response.status_code == 500
    assert response.json() == {"detail": "internal_error"}
    assert snapshot(engine) == before


def test_confirmation_of_an_outdated_preview_is_refused(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    data = statement(RENT, BOOKS)
    token = preview(client, data, account)["token"]
    run_import(client, statement(RENT), account)
    before = snapshot(engine)

    response = confirm(client, data, account, token)

    assert response.status_code == 409
    assert response.json() == {"detail": "preview_outdated"}
    assert snapshot(engine) == before


def test_token_belongs_to_the_previewed_file(client: TestClient, account: int) -> None:
    token = preview(client, statement(RENT), account)["token"]

    response = confirm(client, statement(SALARY), account, token)

    assert response.status_code == 409


def test_simultaneous_confirmations_add_once(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    data = statement(RENT, SALARY)
    token = preview(client, data, account)["token"]
    start = threading.Barrier(4)

    def attempt(_: int) -> int:
        start.wait()
        return confirm(client, data, account, token).status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = sorted(pool.map(attempt, range(4)))

    assert statuses == [201, 409, 409, 409]
    assert len(names(engine)) == 2


# --- Undo ------------------------------------------------------------------


def test_undo_removes_only_what_the_import_added(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    run_import(client, statement(RENT), account)
    before = stored(engine)
    second = run_import(client, statement(RENT, SALARY, BAKERY, PENDING), account)

    assert undo(client, second["id"]).status_code == 204

    assert stored(engine) == before
    assert len(client.get("/api/imports").json()) == 1


def test_undo_after_a_later_overlapping_import(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    first = run_import(client, statement(RENT, SALARY, BAKERY), account)
    second = run_import(client, statement(SALARY, BAKERY, BOOKS), account)

    announced = client.get(f"/api/imports/{first['id']}/undo").json()
    assert undo(client, first["id"]).status_code == 204

    assert announced == {
        "removed": 1,
        "kept": 2,
        "manual_changes": 0,
        "unlinked_contracts": [],
        "series_losing_documents": [],
    }
    assert names(engine) == [
        "Beispiel AG",
        "Bäckerei Körnchen",
        "Buchladen Eselsohr",
    ]
    (remaining,) = client.get("/api/imports").json()
    assert remaining["id"] == second["id"]
    assert remaining["transaction_count"] == 3
    assert counts(preview(client, statement(RENT, SALARY, BOOKS), account)) == (
        1,
        2,
        0,
        0,
    )


def test_undoing_both_overlapping_imports_leaves_nothing(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    first = run_import(client, statement(RENT, SALARY), account)
    second = run_import(client, statement(SALARY, BOOKS), account)

    undo(client, first["id"])
    undo(client, second["id"])

    assert snapshot(engine) == [[], [], []]


def test_kept_transaction_passes_to_the_next_import_that_has_it(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    first = run_import(client, statement(RENT), account)
    second = run_import(client, statement(RENT, SALARY), account)
    third = run_import(client, statement(RENT, BOOKS), account)

    undo(client, first["id"])
    undo(client, second["id"])

    assert names(engine) == ["Hausverwaltung Muster", "Buchladen Eselsohr"]
    assert undo(client, third["id"]).status_code == 204
    assert snapshot(engine) == [[], [], []]


def change_manually(engine: sa.Engine, name: str) -> None:
    statement_ = (
        sa.update(Transaction)
        .where(Transaction.counterparty_name == name)
        .values(changed_manually_at=sa.func.current_timestamp())
    )
    with engine.begin() as connection:
        connection.execute(statement_)


def test_undo_asks_before_discarding_manual_changes(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    created = run_import(client, statement(RENT, SALARY), account)
    change_manually(engine, "Beispiel AG")
    before = snapshot(engine)

    announced = client.get(f"/api/imports/{created['id']}/undo").json()
    refused = undo(client, created["id"])

    assert announced == {
        "removed": 2,
        "kept": 0,
        "manual_changes": 1,
        "unlinked_contracts": [],
        "series_losing_documents": [],
    }
    assert refused.status_code == 409
    assert refused.json() == {"detail": "manual_changes"}
    assert snapshot(engine) == before

    assert undo(client, created["id"], discard_manual_changes=True).status_code == 204
    assert snapshot(engine) == [[], [], []]


def test_manual_changes_that_survive_need_no_question(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    first = run_import(client, statement(RENT), account)
    run_import(client, statement(RENT, BOOKS), account)
    change_manually(engine, "Hausverwaltung Muster")

    assert undo(client, first["id"]).status_code == 204

    with Session(engine) as session:
        kept = session.scalar(
            sa.select(Transaction.changed_manually_at).where(
                Transaction.counterparty_name == "Hausverwaltung Muster"
            )
        )
        assert kept is not None


@pytest.mark.parametrize("method", ["get", "delete"])
def test_unknown_import_cannot_be_undone(client: TestClient, method: str) -> None:
    url = "/api/imports/999" + ("/undo" if method == "get" else "")

    response = client.request(method, url)

    assert response.status_code == 404
    assert response.json() == {"detail": "import_not_found"}


# --- Untrusted input -------------------------------------------------------


def test_unreadable_file_is_refused_with_its_location(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    data = statement(entry("Geheimnis4711"))

    response = client.post("/api/imports/preview", json=upload(data, account))

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "invalid_file"
    assert detail["problem"] == "invalid_value"
    assert detail["location"]["entry"] == 1
    assert "Geheimnis4711" not in response.text


@pytest.mark.parametrize(
    "changes",
    [
        {"content": "not base64 Geheimnis4711"},
        {"content": ""},
        {"content": 5},
        {"file_name": ""},
        {"file_name": "Geheimnis4711\n"},
        {"file_name": "x" * 256},
        {"account_id": 0},
        {"account_id": "Geheimnis4711"},
        {"Geheimnis4711": 1},
    ],
)
def test_invalid_upload_is_refused_without_repeating_it(
    client: TestClient, account: int, changes: dict
) -> None:
    body = upload(statement(RENT), account) | changes

    response = client.post("/api/imports/preview", json=body)

    assert response.status_code == 422
    assert "Geheimnis4711" not in response.text


@pytest.mark.parametrize("announced", [True, False])
def test_oversized_request_is_refused(client: TestClient, announced: bool) -> None:
    chunk = b" " * (1024 * 1024)
    body = chunk * 17 if announced else (chunk for _ in range(17))

    response = client.post(
        "/api/imports/preview",
        content=body,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 413
    assert response.json() == {"detail": "request_too_large"}


def test_file_of_the_largest_allowed_size_reaches_the_parser(
    client: TestClient, account: int
) -> None:
    data = b" " * (10 * 1024 * 1024 + 1)

    response = client.post("/api/imports/preview", json=upload(data, account))

    assert response.json()["detail"]["problem"] == "file_too_large"


def test_foreign_origin_imports_nothing(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    token = preview(client, statement(RENT), account)["token"]

    response = client.post(
        "/api/imports",
        json=upload(statement(RENT), account, token=token, decisions=[]),
        headers={"Origin": "http://attacker.invalid"},
    )

    assert response.status_code == 403
    assert snapshot(engine) == [[], [], []]
