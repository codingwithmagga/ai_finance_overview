"""Transfers between own accounts: finding, linking, and what they change."""

import pytest
import sqlalchemy as sa
from camt_documents import entry
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_imports_api import (
    confirm,
    new_account,
    preview,
    run_import,
    statement,
    undo,
)

from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.models import (
    Transfer,
    TransferMember,
    TransferRejection,
)
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
FIRST_IBAN = "DE00000000000000000001"
SECOND_IBAN = "DE00000000000000000002"
THIRD_IBAN = "DE00000000000000000003"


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
def giro(client: TestClient) -> int:
    return new_account(client, "Invented giro")


@pytest.fixture
def savings(client: TestClient) -> int:
    return new_account(client, "Invented savings")


def sent(amount: str = "50.00", day: int = 5, **options: object) -> str:
    """Money that left the first account for the second."""
    options = {"counterparty_iban": SECOND_IBAN, "name": "Invented Owner"} | options
    return entry(amount, "DBIT", day=day, purpose="Sparrate", **options)


def received(amount: str = "50.00", day: int = 5, **options: object) -> str:
    """Money that reached the second account from the first."""
    options = {"counterparty_iban": FIRST_IBAN, "name": "Invented Owner"} | options
    return entry(amount, "CRDT", day=day, purpose="Sparrate", **options)


def import_into(client: TestClient, account: int, iban: str, *entries: str) -> dict:
    return run_import(client, statement(*entries, iban=iban), account)


def search(client: TestClient, **body: object) -> dict:
    response = client.post("/api/transactions/search", json=body)
    assert response.status_code == 200, response.json()
    return response.json()


def detect(client: TestClient) -> dict:
    response = client.post("/api/transfers/detect")
    assert response.status_code == 200, response.json()
    return response.json()


def link(client: TestClient, *ids: int):
    return client.post("/api/transfers", json={"transaction_ids": list(ids)})


def listed(client: TestClient) -> dict:
    response = client.get("/api/transfers")
    assert response.status_code == 200
    return response.json()


def ids_by_account(client: TestClient, account: int) -> list[int]:
    result = search(
        client, account_ids=[account], sort="booking_date", order="ascending"
    )
    return [item["id"] for item in result["items"]]


def transfer_rows(engine: sa.Engine) -> tuple[int, int, int]:
    with Session(engine) as session:
        return tuple(  # type: ignore[return-value]
            session.scalar(sa.select(sa.func.count()).select_from(table))
            for table in (Transfer, TransferMember, TransferRejection)
        )


def test_certain_pair_is_linked_when_the_second_import_is_confirmed(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    assert listed(client)["total"] == 0

    import_into(client, savings, SECOND_IBAN, received())

    transfers = listed(client)
    assert transfers["total"] == 1
    assert transfers["items"][0]["source"] == "auto"
    outgoing, incoming = transfers["items"][0]["transactions"]
    assert (outgoing["amount_minor"], incoming["amount_minor"]) == (-5000, 5000)
    assert outgoing["transfer"] == {"id": 1, "source": "auto", "paired": True}


def test_transfers_are_neither_income_nor_expense(
    client: TestClient, giro: int, savings: int
) -> None:
    salary = entry("2850.00", "CRDT", day=2, name="Invented Employer")
    import_into(client, giro, FIRST_IBAN, sent(), salary)
    import_into(client, savings, SECOND_IBAN, received())

    everything = search(client)
    assert everything["matching_count"] == 3
    assert everything["transfer_count"] == 2
    assert everything["totals"] == [
        {
            "currency": "EUR",
            "currency_exponent": 2,
            "income_minor": 285000,
            "expense_minor": 0,
            "booked_count": 1,
        }
    ]
    assert search(client, direction="expense")["matching_count"] == 0
    assert search(client, direction="income")["matching_count"] == 1
    assert search(client, transfer=True)["matching_count"] == 2
    assert search(client, transfer=False)["matching_count"] == 1
    assert search(client, uncategorized=True, transfer=None)["matching_count"] == 1


def test_booking_dates_may_differ_within_the_window(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent(day=5))
    import_into(client, savings, SECOND_IBAN, received(day=9))

    assert listed(client)["total"] == 1


def test_booking_dates_too_far_apart_are_not_linked(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent(day=5))
    import_into(client, savings, SECOND_IBAN, received(day=11))

    assert listed(client)["total"] == 0
    assert detect(client) == {"linked": 0, "suggestions": []}


@pytest.mark.parametrize(
    "other",
    [
        received("50.01"),
        received(currency="USD"),
        received(counterparty_iban=THIRD_IBAN),
        received(pending=True),
    ],
    ids=["amount", "currency", "other iban", "pending"],
)
def test_pairs_that_do_not_fit_are_not_linked(
    client: TestClient, giro: int, savings: int, other: str
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, other)

    assert listed(client)["total"] == 0
    assert detect(client)["suggestions"] == []


def test_same_account_is_never_a_pair(client: TestClient, giro: int) -> None:
    import_into(client, giro, FIRST_IBAN, sent(), received())

    assert detect(client) == {"linked": 0, "suggestions": []}


def test_a_pair_without_iban_evidence_is_left_alone(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent(counterparty_iban=None))
    import_into(client, savings, SECOND_IBAN, received(counterparty_iban=None))

    assert detect(client) == {"linked": 0, "suggestions": []}


def test_evidence_from_one_side_is_suggested_not_linked(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received(counterparty_iban=None))

    assert listed(client)["total"] == 0
    result = detect(client)
    assert result["linked"] == 0
    [suggestion] = result["suggestions"]
    assert suggestion["certainty"] == "unconfirmed"
    assert suggestion["outgoing"]["amount_minor"] == -5000
    assert suggestion["incoming"]["amount_minor"] == 5000
    assert listed(client)["total"] == 0


def test_equal_amounts_on_one_day_go_to_the_user(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent(), sent())
    import_into(client, savings, SECOND_IBAN, received(), received())

    assert listed(client)["total"] == 0
    result = detect(client)
    assert result["linked"] == 0
    assert len(result["suggestions"]) == 4
    assert {s["certainty"] for s in result["suggestions"]} == {"ambiguous"}


def test_after_a_decision_the_identical_rest_is_certain(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent(), sent())
    import_into(client, savings, SECOND_IBAN, received(), received())
    out_1, out_2 = ids_by_account(client, giro)
    in_1, in_2 = ids_by_account(client, savings)

    assert link(client, out_1, in_2).status_code == 201

    result = detect(client)
    assert result["linked"] == 1
    assert result["suggestions"] == []
    members = {
        item["transactions"][0]["id"]: item["transactions"][1]["id"]
        for item in listed(client)["items"]
    }
    assert members == {out_1: in_2, out_2: in_1}


def test_rejecting_one_candidate_does_not_promote_the_other(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received(day=5), received(day=6))
    [outgoing] = ids_by_account(client, giro)
    first_in, second_in = ids_by_account(client, savings)
    assert listed(client)["total"] == 0

    rejected = client.post(
        "/api/transfers/rejections", json={"transaction_ids": [outgoing, first_in]}
    )

    assert rejected.status_code == 204
    result = detect(client)
    assert result["linked"] == 0
    [remaining] = result["suggestions"]
    assert remaining["incoming"]["id"] == second_in


def test_manual_link_of_a_pair(client: TestClient, giro: int, savings: int) -> None:
    import_into(client, giro, FIRST_IBAN, sent(counterparty_iban=None))
    import_into(client, savings, SECOND_IBAN, received(counterparty_iban=None))
    [outgoing] = ids_by_account(client, giro)
    [incoming] = ids_by_account(client, savings)

    response = link(client, incoming, outgoing)

    assert response.status_code == 201
    body = response.json()
    assert body["source"] == "manual"
    assert [t["id"] for t in body["transactions"]] == [outgoing, incoming]
    assert search(client)["totals"] == []
    detail = client.get(f"/api/transactions/{outgoing}").json()
    assert detail["transfer"]["paired"] is True
    assert detail["transfer_partner"]["id"] == incoming
    assert (
        client.get(f"/api/transactions/{incoming}").json()["transfer_partner"]["id"]
        == outgoing
    )


def test_one_sided_transfer_when_the_other_account_is_not_imported(
    client: TestClient, giro: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent(), entry("10.00", day=6))
    [outgoing, other] = ids_by_account(client, giro)

    response = link(client, outgoing)

    assert response.status_code == 201
    assert response.json()["transactions"][0]["transfer"]["paired"] is False
    totals = search(client)["totals"]
    assert [(t["expense_minor"], t["booked_count"]) for t in totals] == [(-1000, 1)]
    assert (
        client.get(f"/api/transactions/{outgoing}").json()["transfer_partner"] is None
    )
    assert client.get(f"/api/transactions/{other}").json()["transfer"] is None


def test_a_transaction_belongs_to_at_most_one_transfer(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received())
    [outgoing] = ids_by_account(client, giro)

    assert link(client, outgoing).status_code == 409
    assert link(client, outgoing).json()["detail"] == "already_linked"


@pytest.mark.parametrize(
    "other",
    [received("50.01"), received(currency="USD"), received(pending=True)],
    ids=["amount", "currency", "pending"],
)
def test_manual_pair_must_fit(
    client: TestClient, giro: int, savings: int, other: str
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, other)
    [outgoing] = ids_by_account(client, giro)
    [incoming] = search(client, account_ids=[savings])["items"]

    response = link(client, outgoing, incoming["id"])

    assert response.status_code == 422
    assert response.json()["detail"] == "invalid_transfer"
    assert transfer_rows(client.app.state.database) == (0, 0, 0)


def test_manual_pair_needs_two_accounts(client: TestClient, giro: int) -> None:
    import_into(client, giro, FIRST_IBAN, sent(), received())
    ids = ids_by_account(client, giro)

    assert link(client, *ids).status_code == 422


@pytest.mark.parametrize("ids", [[], [1, 2, 3], [1, 1], [999]])
def test_invalid_requests_are_refused(
    client: TestClient, giro: int, ids: list[int]
) -> None:
    import_into(client, giro, FIRST_IBAN, sent(), received(), sent(day=7))

    response = link(client, *ids)

    assert response.status_code in (404, 422)
    assert transfer_rows(client.app.state.database) == (0, 0, 0)


def test_unlinking_is_remembered(client: TestClient, giro: int, savings: int) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received())

    assert client.delete("/api/transfers/1").status_code == 204

    assert listed(client)["total"] == 0
    assert search(client)["transfer_count"] == 0
    assert detect(client) == {"linked": 0, "suggestions": []}
    # Even another import does not link them again.
    import_into(client, giro, FIRST_IBAN, sent(day=20))
    assert listed(client)["total"] == 0


def test_manual_link_replaces_an_earlier_rejection(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received())
    client.delete("/api/transfers/1")
    [outgoing] = ids_by_account(client, giro)
    [incoming] = ids_by_account(client, savings)

    assert link(client, outgoing, incoming).status_code == 201

    assert transfer_rows(client.app.state.database) == (1, 2, 0)


def test_unlinking_a_one_sided_transfer_rejects_nothing(
    client: TestClient, giro: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    [outgoing] = ids_by_account(client, giro)
    link(client, outgoing)

    assert client.delete("/api/transfers/1").status_code == 204

    assert transfer_rows(client.app.state.database) == (0, 0, 0)
    assert search(client)["totals"][0]["expense_minor"] == -5000


def test_unknown_transfer_is_reported(client: TestClient) -> None:
    response = client.delete("/api/transfers/7")

    assert (response.status_code, response.json()["detail"]) == (
        404,
        "transfer_not_found",
    )


@pytest.mark.parametrize(
    "known", [[1], [1, 1], [1, 99]], ids=["one", "same", "unknown"]
)
def test_rejecting_a_pair_needs_two_known_transactions(
    client: TestClient, giro: int, known: list[int]
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())

    response = client.post("/api/transfers/rejections", json={"transaction_ids": known})

    assert response.status_code in (404, 422)
    assert transfer_rows(client.app.state.database) == (0, 0, 0)


def test_detecting_twice_changes_nothing(
    client: TestClient, giro: int, savings: int, engine: sa.Engine
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received())
    before = transfer_rows(engine)

    assert detect(client) == {"linked": 0, "suggestions": []}
    assert transfer_rows(engine) == before


def test_detecting_finds_pairs_that_were_stored_before_this_feature(
    client: TestClient, giro: int, savings: int, engine: sa.Engine
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received())
    with engine.begin() as connection:
        connection.execute(sa.delete(TransferMember.__table__))
        connection.execute(sa.delete(Transfer.__table__))

    assert detect(client)["linked"] == 1
    assert listed(client)["total"] == 1


def test_importing_the_same_file_again_leaves_the_links_alone(
    client: TestClient, giro: int, savings: int, engine: sa.Engine
) -> None:
    data = statement(received(), iban=SECOND_IBAN)
    import_into(client, giro, FIRST_IBAN, sent())
    run_import(client, data, savings)
    before = transfer_rows(engine)

    response = confirm(client, data, savings, preview(client, data, savings)["token"])

    assert response.status_code == 409
    assert transfer_rows(engine) == before


def test_undoing_an_import_removes_the_transfer_and_restores_the_other_side(
    client: TestClient, giro: int, savings: int, engine: sa.Engine
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    second = import_into(client, savings, SECOND_IBAN, received())

    assert undo(client, second["id"]).status_code == 204

    assert transfer_rows(engine) == (0, 0, 0)
    assert search(client)["transfer_count"] == 0
    [item] = search(client)["items"]
    assert item["transfer"] is None
    assert search(client)["totals"][0]["expense_minor"] == -5000


def test_undoing_and_importing_again_links_again(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    second = import_into(client, savings, SECOND_IBAN, received())
    undo(client, second["id"])

    import_into(client, savings, SECOND_IBAN, received())

    assert listed(client)["total"] == 1


def test_undoing_an_import_keeps_a_transfer_whose_sides_both_remain(
    client: TestClient, giro: int, savings: int, engine: sa.Engine
) -> None:
    first = import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received())
    # A later file of the first account holds the same transaction.
    import_into(client, giro, FIRST_IBAN, sent(), sent("7.00", day=8))

    assert undo(client, first["id"]).status_code == 204

    assert transfer_rows(engine) == (1, 2, 0)


def test_undoing_removes_a_one_sided_transfer_with_its_transaction(
    client: TestClient, giro: int, engine: sa.Engine
) -> None:
    done = import_into(client, giro, FIRST_IBAN, sent())
    [outgoing] = ids_by_account(client, giro)
    link(client, outgoing)

    assert undo(client, done["id"], discard_manual_changes=True).status_code == 204

    assert transfer_rows(engine) == (0, 0, 0)


def test_undo_asks_before_dropping_a_transfer_that_was_decided_by_hand(
    client: TestClient, giro: int
) -> None:
    done = import_into(client, giro, FIRST_IBAN, sent())
    [outgoing] = ids_by_account(client, giro)
    link(client, outgoing)

    assert undo(client, done["id"]).status_code == 409


def test_a_transfer_that_the_app_found_is_undone_without_asking(
    client: TestClient, giro: int, savings: int
) -> None:
    first = import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received())

    assert undo(client, first["id"]).status_code == 204


def test_transfers_are_listed_newest_first_in_pages(
    client: TestClient, giro: int, savings: int
) -> None:
    import_into(client, giro, FIRST_IBAN, sent(day=3), sent("20.00", day=10))
    import_into(
        client, savings, SECOND_IBAN, received(day=3), received("20.00", day=10)
    )

    page = client.get("/api/transfers", params={"page": 1, "page_size": 1}).json()

    assert page["total"] == 2
    assert [i["id"] for i in page["items"]] == [2]
    assert client.get("/api/transfers", params={"page": 3}).json()["items"] == []
    assert client.get("/api/transfers", params={"page_size": 0}).status_code == 422


def test_no_transaction_data_in_logs(
    client: TestClient, giro: int, savings: int, caplog: pytest.LogCaptureFixture
) -> None:
    import_into(client, giro, FIRST_IBAN, sent())
    import_into(client, savings, SECOND_IBAN, received())

    link(client, 999)
    detect(client)

    assert "Invented Owner" not in caplog.text
    assert SECOND_IBAN not in caplog.text
