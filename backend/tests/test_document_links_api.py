"""Links between transactions, series, or contracts and Paperless documents."""

import logging
from collections.abc import Iterator
from datetime import date

import pytest
import sqlalchemy as sa
from camt_documents import entry
from conftest import MemoryKeyStore
from fake_paperless import (
    TOKEN,
    Answer,
    FakePaperless,
    document,
    id_page,
    metadata,
    running,
)
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_imports_api import new_account, run_import, statement, undo
from test_recurring_api import TODAY, Ledger, confirm

from finance_overview import contracts, paperless_client, recurring
from finance_overview.main import create_app
from finance_overview.paperless import TokenVault
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.models import DocumentLink, Transaction

BASE = "http://127.0.0.1:8000"
SERVICE = profiles.demo_profile().key_service


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    schema.upgrade_schema(engine)
    return engine


@pytest.fixture
def client(engine: sa.Engine, key_store: MemoryKeyStore) -> TestClient:
    app = create_app(database=engine, tokens=TokenVault(key_store, SERVICE))
    app.dependency_overrides[recurring.today] = lambda: TODAY
    app.dependency_overrides[contracts.today] = lambda: TODAY
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


@pytest.fixture
def ledger(engine: sa.Engine) -> Ledger:
    return Ledger(engine)


@pytest.fixture
def paperless() -> Iterator[FakePaperless]:
    with running() as fake:
        yield fake


@pytest.fixture
def connected(client: TestClient, paperless: FakePaperless) -> FakePaperless:
    response = client.put(
        "/api/paperless",
        json={"enabled": True, "base_url": paperless.url, "token": TOKEN},
    )
    assert response.status_code == 200, response.json()
    serve(paperless, 7)
    paperless.answer = Answer(body=id_page(7))
    return paperless


@pytest.fixture
def requests_made(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    made: list[object] = []
    real = paperless_client.connect

    def recording(address: paperless_client.Address) -> object:
        made.append(address)
        return real(address)

    monkeypatch.setattr(paperless_client, "connect", recording)
    return made


def serve(fake: FakePaperless, document_id: int, title: str = "Invented receipt"):
    fake.routes[f"/api/documents/{document_id}/"] = Answer(
        body=document(document_id, title)
    )
    fake.routes[f"/api/documents/{document_id}/metadata/"] = Answer(body=metadata())


def link(client: TestClient, document_id: int = 7, kind: str = "receipt", **target):
    return client.post(
        "/api/document-links",
        json={"document_id": document_id, "kind": kind, **target},
    )


def linked(client: TestClient, **target) -> dict:
    response = client.get("/api/document-links", params=target)
    assert response.status_code == 200, response.json()
    return response.json()


def new_series(client: TestClient, ledger: Ledger) -> int:
    response = confirm(client, ledger.monthly(4))
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def new_contract(client: TestClient, name: str = "Invented insurance") -> int:
    response = client.post("/api/contracts", json={"name": name})
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def test_a_document_is_linked_with_its_snapshot(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    transaction_id = ledger.add(date(2026, 3, 3))

    response = link(client, transaction_id=transaction_id)

    assert response.status_code == 201, response.json()
    created = response.json()
    assert created == {
        "id": created["id"],
        "document_id": 7,
        "kind": "receipt",
        "confirmed_at": created["confirmed_at"],
        "title": "Invented receipt",
        "document_date": "2026-03-02",
        "missing": False,
        "url": f"{connected.url}/documents/7/details",
    }
    assert linked(client, transaction_id=transaction_id) == {
        "links": [created],
        "paperless": "connected",
    }


def test_linking_marks_the_transaction_as_changed_by_hand(
    client: TestClient, ledger: Ledger, connected: FakePaperless, engine: sa.Engine
) -> None:
    transaction_id = ledger.add(date(2026, 3, 3))

    link(client, transaction_id=transaction_id)

    with Session(engine) as session:
        transaction = session.get(Transaction, transaction_id)
        assert transaction is not None
        assert transaction.changed_manually_at is not None


def test_several_documents_per_target_and_one_document_for_several_targets(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    serve(connected, 8, "Invented invoice")
    first, second = ledger.add(date(2026, 3, 3)), ledger.add(date(2026, 3, 4))
    connected.answer = Answer(body=id_page(7, 8))

    for body in (
        {"transaction_id": first},
        {"transaction_id": first, "document_id": 8},
        {"transaction_id": second},
    ):
        assert link(client, **body).status_code == 201

    assert [
        d["document_id"] for d in linked(client, transaction_id=first)["links"]
    ] == [
        7,
        8,
    ]
    assert len(linked(client, transaction_id=second)["links"]) == 1


def test_a_document_is_linked_to_a_target_once(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    transaction_id = ledger.add(date(2026, 3, 3))
    link(client, transaction_id=transaction_id)

    response = link(client, transaction_id=transaction_id)

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "document_already_linked",
    )


def test_series_and_contracts_get_links(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    series_id = new_series(client, ledger)
    contract_id = new_contract(client)
    connected.answer = Answer(body=id_page(7))

    assert link(client, series_id=series_id, kind="other").status_code == 201
    assert link(client, contract_id=contract_id, kind="contract").status_code == 201

    assert linked(client, series_id=series_id)["links"][0]["kind"] == "other"
    assert linked(client, contract_id=contract_id)["links"][0]["kind"] == "contract"
    [series] = client.post("/api/recurring/detect").json()["series"]
    assert series["document_count"] == 1
    [contract] = client.get("/api/contracts").json()["items"]
    assert contract["document_count"] == 1


@pytest.mark.parametrize(
    "target",
    [
        {},
        {"transaction_id": 1, "series_id": 1},
        {"series_id": 1, "contract_id": 1},
    ],
)
def test_a_link_needs_exactly_one_target(
    client: TestClient, ledger: Ledger, connected: FakePaperless, target: dict
) -> None:
    ledger.add(date(2026, 3, 3))

    assert link(client, **target).status_code == 422
    assert client.get("/api/document-links", params=target).status_code == 422


@pytest.mark.parametrize(
    ("target", "code"),
    [
        ({"transaction_id": 99}, "transaction_not_found"),
        ({"series_id": 99}, "series_not_found"),
        ({"contract_id": 99}, "contract_not_found"),
    ],
)
def test_a_missing_target_is_refused(
    client: TestClient, connected: FakePaperless, target: dict, code: str
) -> None:
    response = link(client, **target)

    assert (response.status_code, response.json()["detail"]) == (404, code)
    assert client.get("/api/document-links", params=target).status_code == 404


@pytest.mark.parametrize("body", [{"document_id": 0}, {"kind": "invoice"}])
def test_invalid_links_are_refused(
    client: TestClient, ledger: Ledger, connected: FakePaperless, body: dict
) -> None:
    transaction_id = ledger.add(date(2026, 3, 3))

    response = client.post(
        "/api/document-links",
        json={"document_id": 7, "kind": "receipt", "transaction_id": transaction_id}
        | body,
    )

    assert response.status_code == 422


def test_a_document_that_paperless_does_not_know_is_refused(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    connected.routes.clear()
    connected.answer = Answer(status=404, body=b'{"detail": "Not found."}')

    response = link(client, transaction_id=ledger.add(date(2026, 3, 3)))

    assert (response.status_code, response.json()["detail"]) == (
        404,
        "document_not_found",
    )


def test_linking_needs_the_connection(
    client: TestClient, ledger: Ledger, requests_made: list[object]
) -> None:
    response = link(client, transaction_id=ledger.add(date(2026, 3, 3)))

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "paperless_disabled",
    )
    assert requests_made == []


def test_a_failing_instance_is_reported_when_linking(
    client: TestClient, ledger: Ledger, connected: FakePaperless, engine: sa.Engine
) -> None:
    connected.routes.clear()
    connected.answer = Answer(status=401)

    response = link(client, transaction_id=ledger.add(date(2026, 3, 3)))

    assert (response.status_code, response.json()["detail"]) == (
        502,
        "paperless_token_rejected",
    )
    with Session(engine) as session:
        assert session.scalars(sa.select(DocumentLink)).all() == []


def test_a_link_is_removed(
    client: TestClient, ledger: Ledger, connected: FakePaperless, engine: sa.Engine
) -> None:
    transaction_id = ledger.add(date(2026, 3, 3))
    created = link(client, transaction_id=transaction_id).json()
    with Session(engine) as session, session.begin():
        transaction = session.get(Transaction, transaction_id)
        assert transaction is not None
        transaction.changed_manually_at = None

    response = client.delete(f"/api/document-links/{created['id']}")

    assert response.status_code == 204
    assert linked(client, transaction_id=transaction_id)["links"] == []
    with Session(engine) as session:
        transaction = session.get(Transaction, transaction_id)
        assert transaction is not None
        assert transaction.changed_manually_at is not None
    assert client.delete(f"/api/document-links/{created['id']}").json() == {
        "detail": "document_link_not_found"
    }


def test_removing_a_link_needs_no_connection(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    created = link(client, transaction_id=ledger.add(date(2026, 3, 3))).json()
    client.put("/api/paperless", json={"enabled": False, "base_url": connected.url})

    assert client.delete(f"/api/document-links/{created['id']}").status_code == 204


def test_links_are_shown_with_their_snapshot_while_paperless_is_off(
    client: TestClient,
    ledger: Ledger,
    connected: FakePaperless,
    requests_made: list[object],
) -> None:
    transaction_id = ledger.add(date(2026, 3, 3))
    link(client, transaction_id=transaction_id)
    client.put("/api/paperless", json={"enabled": False, "base_url": connected.url})
    requests_made.clear()

    result = linked(client, transaction_id=transaction_id)

    assert result["paperless"] == "paperless_disabled"
    [shown] = result["links"]
    assert (shown["title"], shown["missing"]) == ("Invented receipt", None)
    # Opening it in Paperless is up to the browser; the app sends nothing.
    assert shown["url"] == f"{connected.url}/documents/7/details"
    assert requests_made == []


def test_links_are_shown_while_paperless_is_unreachable(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    transaction_id = ledger.add(date(2026, 3, 3))
    link(client, transaction_id=transaction_id)
    connected.answer = Answer(status=500)

    result = linked(client, transaction_id=transaction_id)

    assert result["paperless"] == "paperless_unexpected_status"
    assert [(d["title"], d["missing"]) for d in result["links"]] == [
        ("Invented receipt", None)
    ]


def test_a_document_that_no_longer_exists_is_marked_not_removed(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    serve(connected, 8, "Invented invoice")
    transaction_id = ledger.add(date(2026, 3, 3))
    link(client, transaction_id=transaction_id)
    link(client, document_id=8, transaction_id=transaction_id)
    connected.answer = Answer(body=id_page(8))

    result = linked(client, transaction_id=transaction_id)

    assert result["paperless"] == "connected"
    assert [(d["document_id"], d["missing"]) for d in result["links"]] == [
        (7, True),
        (8, False),
    ]


def test_no_links_need_no_request(
    client: TestClient,
    ledger: Ledger,
    connected: FakePaperless,
    requests_made: list[object],
) -> None:
    result = linked(client, transaction_id=ledger.add(date(2026, 3, 3)))

    assert result == {"links": [], "paperless": "connected"}
    assert requests_made == []


def test_links_survive_new_imports_rules_and_detection(
    client: TestClient, connected: FakePaperless
) -> None:
    account_id = new_account(client)
    bakery = entry(amount="12.34", name="Invented Bakery")
    run_import(client, statement(bakery), account_id)
    [item] = client.post("/api/transactions/search", json={}).json()["items"]
    transaction_id = item["id"]
    link(client, transaction_id=transaction_id)
    connected.answer = Answer(body=id_page(7))

    # A later statement that holds the same transaction again.
    later = statement(bakery, entry(amount="5.00", name="Invented Kiosk", day=6))
    run_import(client, later, account_id)
    client.post("/api/recurring/detect")
    rule = {
        "category_id": 1,
        "conditions": [
            {"field": "counterparty", "operator": "contains", "value": "Bakery"}
        ],
    }
    assert client.post("/api/rules", json=rule).status_code == 201

    assert len(linked(client, transaction_id=transaction_id)["links"]) == 1


def test_undoing_an_import_with_linked_transactions_asks_first(
    client: TestClient, connected: FakePaperless, engine: sa.Engine
) -> None:
    account_id = new_account(client)
    batch = run_import(client, statement(entry(amount="12.34")), account_id)
    [item] = client.post("/api/transactions/search", json={}).json()["items"]
    link(client, transaction_id=item["id"])

    assert client.get(f"/api/imports/{batch['id']}/undo").json()["manual_changes"] == 1
    assert undo(client, batch["id"]).json()["detail"] == "manual_changes"
    assert undo(client, batch["id"], discard_manual_changes=True).status_code == 204
    with Session(engine) as session:
        assert session.scalars(sa.select(DocumentLink)).all() == []


def test_undo_preview_names_series_that_would_lose_their_documents(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    series_id = new_series(client, ledger)
    link(client, series_id=series_id, kind="other")
    new_series(client, ledger)

    preview = client.get(f"/api/imports/{ledger.batch_id}/undo").json()

    assert preview["series_losing_documents"] == [
        {"id": series_id, "name": "Invented Streaming", "document_count": 1}
    ]


def test_taking_back_a_series_removes_its_links(
    client: TestClient, ledger: Ledger, connected: FakePaperless, engine: sa.Engine
) -> None:
    series_id = new_series(client, ledger)
    link(client, series_id=series_id, kind="other")

    assert client.delete(f"/api/recurring/series/{series_id}").status_code == 204

    with Session(engine) as session:
        assert session.scalars(sa.select(DocumentLink)).all() == []


def test_deleting_a_contract_removes_its_links(
    client: TestClient, connected: FakePaperless, engine: sa.Engine
) -> None:
    contract_id = new_contract(client)
    link(client, contract_id=contract_id, kind="contract")

    assert client.delete(f"/api/contracts/{contract_id}").status_code == 204

    with Session(engine) as session:
        assert session.scalars(sa.select(DocumentLink)).all() == []


def test_titles_never_reach_the_log(
    client: TestClient,
    ledger: Ledger,
    connected: FakePaperless,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    transaction_id = ledger.add(date(2026, 3, 3))
    link(client, transaction_id=transaction_id)
    connected.answer = Answer(status=500)
    linked(client, transaction_id=transaction_id)

    assert "Invented receipt" not in caplog.text
    assert TOKEN not in caplog.text
