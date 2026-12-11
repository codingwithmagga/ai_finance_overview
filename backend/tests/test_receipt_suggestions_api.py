"""Receipt suggestions for a transaction, against a stand-in Paperless."""

import logging
from collections.abc import Iterator
from datetime import UTC, date, datetime
from urllib.parse import parse_qs, urlsplit

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fake_paperless import (
    TOKEN,
    Answer,
    FakePaperless,
    document,
    found,
    found_page,
    metadata,
    name_page,
    running,
)
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_recurring_api import TODAY, Ledger, confirm

from finance_overview import contracts, recurring
from finance_overview.main import create_app
from finance_overview.paperless import TokenVault
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.models import CorrespondentPair, Transaction

BASE = "http://127.0.0.1:8000"
SERVICE = profiles.demo_profile().key_service
SHOP = "Erfundener Laden GmbH"
RECEIPT = found(7, "Rechnung 2026-031", "2026-03-08", correspondent=3)
OTHER = found(8, "Quittung", "2026-03-12", correspondent=5, content="Anderes 49,99")
STATEMENT = found(
    9,
    "Kontoauszug März",
    "2026-03-31",
    correspondent=None,
    tags=(4,),
    content="01.03. Erfundener Laden 49,99\n02.03. Miete 800,00",
)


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
    serve(paperless, RECEIPT, STATEMENT, OTHER)
    return paperless


CORRESPONDENTS = {3: "Erfundener Laden", 5: "Anderer Laden"}


def serve(fake: FakePaperless, *documents: dict[str, object]) -> None:
    """Answer searches with these documents, and names for the ids asked."""
    fake.routes["/api/documents/"] = Answer(body=found_page(*documents))

    def names(path: str) -> Answer:
        asked = parse_qs(urlsplit(path).query)["id__in"][0].split(",")
        known = [(int(i), CORRESPONDENTS[int(i)]) for i in asked]
        return Answer(body=name_page(*known))

    fake.responders["/api/correspondents/"] = names


def searches(fake: FakePaperless) -> list[dict[str, list[str]]]:
    return [
        parse_qs(urlsplit(r.path).query)
        for r in fake.requests
        if r.path.startswith("/api/documents/?")
    ]


def shop_payment(ledger: Ledger, day: date = date(2026, 3, 10), **kw) -> int:
    return ledger.add(day, -4999, SHOP, **kw)


def suggestions(client: TestClient, transaction_id: int) -> dict:
    response = client.get(f"/api/transactions/{transaction_id}/document-suggestions")
    assert response.status_code == 200, response.json()
    return response.json()


def suggested_ids(client: TestClient, transaction_id: int) -> list[int]:
    listed = suggestions(client, transaction_id)["suggestions"]
    return [s["document_id"] for s in listed]


def exclude(client: TestClient, **settings: object) -> None:
    response = client.put("/api/paperless/suggestion-settings", json=settings)
    assert response.status_code == 200, response.json()


def reject(client: TestClient, transaction_id: int, document_id: int):
    return client.post(
        f"/api/transactions/{transaction_id}/document-suggestions/"
        f"{document_id}/rejection"
    )


def update(engine: sa.Engine, transaction_id: int, **values: object) -> None:
    with Session(engine) as session, session.begin():
        transaction = session.get(Transaction, transaction_id)
        assert transaction is not None
        for name, value in values.items():
            setattr(transaction, name, value)


def test_a_matching_receipt_is_ranked_first_with_its_reasons(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    transaction_id = shop_payment(ledger)

    result = suggestions(client, transaction_id)

    assert result["paperless"] == "connected"
    assert result["window_days"] == 14
    first = result["suggestions"][0]
    assert first == {
        "document_id": 7,
        "title": "Rechnung 2026-031",
        "document_date": "2026-03-08",
        "correspondent": "Erfundener Laden",
        "level": "amount_counterparty_date",
        "criteria": ["amount", "correspondent"],
        "passage": "Erfundener Laden Summe 49,99 EUR",
        "linked_elsewhere": 0,
        "url": f"{connected.url}/documents/7/details",
    }
    assert [s["document_id"] for s in result["suggestions"]] == [7, 8]


def test_an_excluded_bank_statement_is_not_suggested(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    transaction_id = shop_payment(ledger)
    serve(connected, STATEMENT)
    # Without the exclusion, the statement matches amount, name, and date.
    exclude(client, window_days=30)
    assert suggested_ids(client, transaction_id) == [9]
    connected.requests.clear()

    exclude(client, excluded_tags=[4])

    assert suggested_ids(client, transaction_id) == []
    assert all(s["tags__id__none"] == ["4"] for s in searches(connected))


def test_an_excluded_document_type_is_not_suggested(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    transaction_id = shop_payment(ledger)
    serve(connected, found(7, document_type=2))
    exclude(client, excluded_document_types=[2, 6])

    assert suggested_ids(client, transaction_id) == []
    assert all(s["document_type__id__none"] == ["2,6"] for s in searches(connected))


def test_searches_the_window_by_amount_twice(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    suggestions(client, shop_payment(ledger, date(2026, 3, 10)))

    by_content, by_text = searches(connected)
    for search in (by_content, by_text):
        assert search["created__gte"] == ["2026-02-24"]
        assert search["created__lte"] == ["2026-03-24"]
        assert search["page_size"] == ["25"]
        assert "content" in search["fields"][0]
    assert by_content["content__icontains"] == ["49,99"]
    # Quoted, so that Paperless does not search for 49 and 99 apart.
    assert by_text["query"] == ['"49,99"']


def test_documents_outside_the_window_or_by_date_only_are_not_suggested(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    transaction_id = shop_payment(ledger)
    serve(
        connected,
        found(1, created="2026-02-20"),
        found(2, created=None),
        found(3, correspondent=5, content="Summe 12,00"),
        found(4, correspondent=5, content="Summe 149,99 und 1.049,99"),
    )

    assert suggested_ids(client, transaction_id) == []


def test_a_payment_of_a_yearly_series_looks_further(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    ids = [shop_payment(ledger, date(year, 3, 10)) for year in (2024, 2025, 2026)]
    response = confirm(client, ids)
    assert response.status_code == 201, response.json()
    serve(connected, found(7, created="2026-01-30"))

    result = suggestions(client, ids[-1])

    assert result["window_days"] == 45
    assert [s["document_id"] for s in result["suggestions"]] == [7]
    assert searches(connected)[0]["created__gte"] == ["2026-01-24"]


def test_the_windows_are_configurable(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    exclude(client, window_days=1, yearly_window_days=60)
    serve(connected, RECEIPT, found(8, created="2026-03-11", correspondent=5))

    result = suggestions(client, shop_payment(ledger))

    assert result["window_days"] == 1
    assert [s["document_id"] for s in result["suggestions"]] == [8]
    assert searches(connected)[0]["created__gte"] == ["2026-03-09"]


def test_the_purchase_date_is_the_reference(
    client: TestClient, ledger: Ledger, engine: sa.Engine, connected: FakePaperless
) -> None:
    transaction_id = shop_payment(ledger, date(2026, 3, 30))
    update(engine, transaction_id, purchase_date=date(2026, 3, 9))

    assert suggested_ids(client, transaction_id) == [7, 8]
    assert searches(connected)[0]["created__gte"] == ["2026-02-23"]


def test_a_foreign_card_payment_also_looks_for_the_original_amount(
    client: TestClient, ledger: Ledger, engine: sa.Engine, connected: FakePaperless
) -> None:
    transaction_id = ledger.add(date(2026, 3, 10), -123456, SHOP)
    update(
        engine, transaction_id, original_amount_minor=-133700, original_currency="USD"
    )
    serve(connected, found(7, content="Erfundener Laden total USD 1,337.00"))

    result = suggestions(client, transaction_id)

    assert [s["criteria"] for s in result["suggestions"]] == [
        ["original_amount", "correspondent"]
    ]
    texts = [s.get("content__icontains") or s.get("query") for s in searches(connected)]
    assert texts == [["234,56"], ['"1234,56"'], ["337,00"], ['"1337,00"']]


def test_thousands_separators_and_negative_amounts_are_matched(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    transaction_id = ledger.add(date(2026, 3, 10), -123456, SHOP)
    serve(
        connected,
        found(1, content="Erfundener Laden Gesamt 1.234,56 €"),
        found(2, content="Erfundener Laden Gesamt 1234,56 €"),
        # Only "possible" with the shop as its correspondent; so another one.
        found(3, correspondent=5, content="Gesamt 11.234,56 €"),
    )

    assert suggested_ids(client, transaction_id) == [1, 2]


def test_a_rejected_suggestion_does_not_return(
    client: TestClient, ledger: Ledger, engine: sa.Engine, connected: FakePaperless
) -> None:
    transaction_id = shop_payment(ledger)

    assert reject(client, transaction_id, 7).status_code == 204
    assert reject(client, transaction_id, 7).status_code == 204

    assert suggested_ids(client, transaction_id) == [8]
    with Session(engine) as session:
        transaction = session.get(Transaction, transaction_id)
        assert transaction is not None
        assert transaction.changed_manually_at is not None
    # Only for this transaction.
    assert suggested_ids(client, shop_payment(ledger)) == [7, 8]


def test_a_confirmed_suggestion_becomes_a_link_and_leaves(
    client: TestClient, ledger: Ledger, engine: sa.Engine, connected: FakePaperless
) -> None:
    transaction_id = shop_payment(ledger)
    connected.routes["/api/documents/7/"] = Answer(
        body=document(7, "Rechnung 2026-031", "2026-03-08", correspondent=3)
    )
    connected.routes["/api/documents/7/metadata/"] = Answer(body=metadata())

    response = client.post(
        "/api/document-links",
        json={"transaction_id": transaction_id, "document_id": 7, "kind": "receipt"},
    )

    assert response.status_code == 201, response.json()
    assert suggested_ids(client, transaction_id) == [8]
    with Session(engine) as session:
        pairs = session.scalars(sa.select(CorrespondentPair)).all()
        assert [(p.counterparty, p.correspondent_id) for p in pairs] == [
            ("erfundener laden", 3)
        ]


def test_a_remembered_correspondent_ranks_higher_and_is_searched(
    client: TestClient, ledger: Ledger, engine: sa.Engine, connected: FakePaperless
) -> None:
    with Session(engine) as session, session.begin():
        session.add(
            CorrespondentPair(
                counterparty="erfundener laden",
                correspondent_id=5,
                confirmed_at=datetime(2026, 1, 1, tzinfo=UTC),
            )
        )
    later = shop_payment(ledger, date(2026, 3, 10))

    result = suggestions(client, later)

    assert [s["document_id"] for s in result["suggestions"]] == [8, 7]
    assert result["suggestions"][0]["criteria"] == ["amount", "remembered"]
    assert searches(connected)[-1]["correspondent__id__in"] == ["5"]


def test_documents_linked_elsewhere_are_shown_with_a_notice(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    first, second = shop_payment(ledger), shop_payment(ledger)
    connected.routes["/api/documents/7/"] = Answer(body=document(7))
    connected.routes["/api/documents/7/metadata/"] = Answer(body=metadata())
    response = client.post(
        "/api/document-links",
        json={"transaction_id": first, "document_id": 7, "kind": "receipt"},
    )
    assert response.status_code == 201, response.json()

    listed = suggestions(client, second)["suggestions"]

    assert [(s["document_id"], s["linked_elsewhere"]) for s in listed] == [
        (7, 1),
        (8, 0),
    ]


def test_without_paperless_there_are_no_suggestions_and_no_requests(
    client: TestClient, ledger: Ledger, paperless: FakePaperless
) -> None:
    transaction_id = shop_payment(ledger)

    result = suggestions(client, transaction_id)

    assert result == {
        "paperless": "paperless_disabled",
        "window_days": None,
        "suggestions": [],
    }
    assert paperless.requests == []


def test_a_failing_instance_is_reported_without_suggestions(
    client: TestClient, ledger: Ledger, connected: FakePaperless
) -> None:
    connected.routes["/api/documents/"] = Answer(status=500, body=b"{}")

    result = suggestions(client, shop_payment(ledger))

    assert result["paperless"] == "paperless_unexpected_status"
    assert result["suggestions"] == []


def test_a_transaction_without_a_date_is_not_searched(
    client: TestClient, ledger: Ledger, engine: sa.Engine, connected: FakePaperless
) -> None:
    transaction_id = shop_payment(ledger)
    update(engine, transaction_id, booking_date=None, status="pending")

    result = suggestions(client, transaction_id)

    assert result == {"paperless": "connected", "window_days": None, "suggestions": []}
    assert searches(connected) == []


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/transactions/999/document-suggestions"),
        ("POST", "/api/transactions/999/document-suggestions/7/rejection"),
    ],
)
def test_an_unknown_transaction_is_refused(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, path)

    assert response.status_code == 404
    assert response.json() == {"detail": "transaction_not_found"}


@pytest.mark.parametrize("document_id", [0, 2**31])
def test_an_invalid_document_number_is_refused(
    client: TestClient, ledger: Ledger, document_id: int
) -> None:
    assert reject(client, shop_payment(ledger), document_id).status_code == 422


def test_suggestions_write_no_content_names_or_titles_to_logs(
    client: TestClient,
    ledger: Ledger,
    connected: FakePaperless,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)

    suggestions(client, shop_payment(ledger))

    for secret in ("49,99", "Erfundener", "Rechnung 2026", TOKEN):
        assert secret not in caplog.text


def test_suggestion_settings_have_defaults_and_are_stored(client: TestClient) -> None:
    assert client.get("/api/paperless/suggestion-settings").json() == {
        "excluded_tags": [],
        "excluded_document_types": [],
        "window_days": 14,
        "yearly_window_days": 45,
    }

    response = client.put(
        "/api/paperless/suggestion-settings",
        json={"excluded_tags": [9, 4, 9], "excluded_document_types": [2]},
    )

    expected = {
        "excluded_tags": [4, 9],
        "excluded_document_types": [2],
        "window_days": 14,
        "yearly_window_days": 45,
    }
    assert response.json() == expected
    assert client.get("/api/paperless/suggestion-settings").json() == expected


@pytest.mark.parametrize(
    "settings",
    [
        {"window_days": 0},
        {"window_days": 367},
        {"yearly_window_days": "45"},
        {"excluded_tags": [0]},
        {"excluded_tags": ["4"]},
        {"excluded_tags": list(range(1, 202))},
        {"excluded_document_types": [2**31]},
        {"other": 1},
    ],
)
def test_invalid_suggestion_settings_are_refused(
    client: TestClient, settings: dict[str, object]
) -> None:
    response = client.put("/api/paperless/suggestion-settings", json=settings)

    assert response.status_code == 422


def test_the_tags_and_document_types_to_exclude_come_from_paperless(
    client: TestClient, connected: FakePaperless
) -> None:
    connected.routes["/api/tags/"] = Answer(
        body=name_page((4, "Kontoauszug"), (1, "Bank"))
    )
    connected.routes["/api/document_types/"] = Answer(body=name_page((2, "Auszug")))

    response = client.get("/api/paperless/choices")

    assert response.status_code == 200, response.json()
    assert response.json() == {
        "tags": [{"id": 1, "name": "Bank"}, {"id": 4, "name": "Kontoauszug"}],
        "document_types": [{"id": 2, "name": "Auszug"}],
    }


def test_choices_need_a_connection(client: TestClient) -> None:
    response = client.get("/api/paperless/choices")

    assert response.status_code == 409
    assert response.json() == {"detail": "paperless_disabled"}


def test_failing_choices_are_reported(
    client: TestClient, connected: FakePaperless
) -> None:
    connected.routes["/api/tags/"] = Answer(status=403, body=b"{}")

    response = client.get("/api/paperless/choices")

    assert response.status_code == 502
    assert response.json() == {"detail": "paperless_forbidden"}
