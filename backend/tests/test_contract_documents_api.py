"""Contract documents from a stand-in Paperless: suggestions and field values."""

import json
import logging
from collections.abc import Iterator
from urllib.parse import parse_qs, urlsplit

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fake_paperless import (
    TOKEN,
    Answer,
    FakePaperless,
    found,
    found_page,
    metadata,
    name_page,
    running,
)
from fastapi.testclient import TestClient
from test_recurring_api import TODAY

from finance_overview import contracts, recurring
from finance_overview.main import create_app
from finance_overview.paperless import TokenVault
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database

BASE = "http://127.0.0.1:8000"
SERVICE = profiles.demo_profile().key_service
PROVIDER = "Erfundene Versicherung AG"
POLICY_TEXT = """\
Erfundene Versicherung AG
Versicherungsschein Hausrat

Versicherungsnummer: HV-2026-00417
Versicherungsbeginn: 01.03.2026
Mindestlaufzeit: 12 Monate
Der Vertrag verlängert sich stillschweigend um jeweils 12 Monate.
Die Kündigungsfrist beträgt 3 Monate zum Ende der Laufzeit.
Monatsbeitrag: 7,49 EUR
"""
POLICY = found(
    11,
    "Versicherungsschein Hausrat",
    "2026-02-10",
    correspondent=3,
    document_type=8,
    content=POLICY_TEXT,
)
LETTER = found(
    12,
    "Schreiben zur Beitragsanpassung",
    "2026-09-01",
    correspondent=None,
    tags=(6,),
    content="Ihre Erfundene Versicherung informiert: neuer Beitrag ab 2027.",
)
UNRELATED = found(
    13, "Rechnung", "2026-03-08", correspondent=5, content="Summe 49,99 EUR"
)
STATEMENT = found(
    14,
    "Kontoauszug März",
    "2026-03-31",
    correspondent=None,
    tags=(4,),
    content="01.03. Erfundene Versicherung AG 7,49",
)
CORRESPONDENTS = {3: "Erfundene Versicherung", 5: "Anderer Laden"}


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
    serve(paperless, POLICY, LETTER, UNRELATED)
    return paperless


def serve(fake: FakePaperless, *documents: dict[str, object]) -> None:
    """Answer searches, single documents, and correspondents by name or id."""
    fake.routes["/api/documents/"] = Answer(body=found_page(*documents))
    for document in documents:
        path = f"/api/documents/{document['id']}/"
        fake.routes[path] = Answer(body=json.dumps(document).encode())
        fake.routes[f"{path}metadata/"] = Answer(body=metadata())

    def correspondents(path: str) -> Answer:
        query = parse_qs(urlsplit(path).query)
        if "id__in" in query:
            asked = [int(i) for i in query["id__in"][0].split(",")]
            return Answer(body=name_page(*((i, CORRESPONDENTS[i]) for i in asked)))
        word = query["name__icontains"][0].casefold()
        return Answer(
            body=name_page(
                *((i, n) for i, n in CORRESPONDENTS.items() if word in n.casefold())
            )
        )

    fake.responders["/api/correspondents/"] = correspondents


def searches(fake: FakePaperless) -> list[dict[str, list[str]]]:
    return [
        parse_qs(urlsplit(r.path).query)
        for r in fake.requests
        if r.path.startswith("/api/documents/?")
    ]


def new_contract(
    client: TestClient, name: str = "Hausrat", provider: str | None = PROVIDER
) -> int:
    response = client.post("/api/contracts", json={"name": name, "provider": provider})
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def suggestions(client: TestClient, contract_id: int) -> dict:
    response = client.get(f"/api/contracts/{contract_id}/document-suggestions")
    assert response.status_code == 200, response.json()
    return response.json()


def suggested_ids(client: TestClient, contract_id: int) -> list[int]:
    return [s["document_id"] for s in suggestions(client, contract_id)["suggestions"]]


def link(client: TestClient, contract_id: int, document_id: int, kind="contract"):
    response = client.post(
        "/api/document-links",
        json={"contract_id": contract_id, "document_id": document_id, "kind": kind},
    )
    assert response.status_code == 201, response.json()


def fields(client: TestClient, contract_id: int, document_id: int):
    return client.get(f"/api/contracts/{contract_id}/documents/{document_id}/fields")


def choose(client: TestClient, **settings: object) -> None:
    response = client.put("/api/paperless/contract-document-settings", json=settings)
    assert response.status_code == 200, response.json()


# Settings: which tags and document types count as contract documents.


def test_no_tag_or_type_counts_as_contract_document_by_default(
    client: TestClient,
) -> None:
    response = client.get("/api/paperless/contract-document-settings")

    assert response.status_code == 200
    assert response.json() == {"tags": [], "document_types": []}


def test_chosen_tags_and_types_are_stored_sorted_and_once(client: TestClient) -> None:
    choose(client, tags=[6, 2, 6], document_types=[8])

    response = client.get("/api/paperless/contract-document-settings")

    assert response.json() == {"tags": [2, 6], "document_types": [8]}


@pytest.mark.parametrize(
    "settings",
    [
        {"tags": [0], "document_types": []},
        {"tags": ["6"], "document_types": []},
        {"tags": [2**31], "document_types": []},
        {"tags": list(range(1, 202)), "document_types": []},
        {"tags": [], "document_types": [], "extra": True},
    ],
)
def test_invalid_contract_document_settings_are_refused(
    client: TestClient, settings: dict
) -> None:
    response = client.put("/api/paperless/contract-document-settings", json=settings)

    assert response.status_code == 422


def test_contract_settings_leave_receipt_settings_alone(client: TestClient) -> None:
    receipts = {"excluded_tags": [4], "window_days": 20}
    assert (
        client.put("/api/paperless/suggestion-settings", json=receipts).status_code
        == 200
    )

    choose(client, tags=[6], document_types=[])

    stored = client.get("/api/paperless/suggestion-settings").json()
    assert stored["excluded_tags"] == [4]
    assert stored["window_days"] == 20


# Suggestions.


def test_documents_of_the_provider_are_suggested_by_correspondent_and_name(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client)

    listed = suggestions(client, contract_id)

    assert listed["paperless"] == "connected"
    assert [s["document_id"] for s in listed["suggestions"]] == [11, 12]
    policy, letter = listed["suggestions"]
    assert policy == {
        "document_id": 11,
        "title": "Versicherungsschein Hausrat",
        "document_date": "2026-02-10",
        "correspondent": "Erfundene Versicherung",
        "criteria": ["correspondent", "name_in_title"],
        "passage": policy["passage"],
        "linked_elsewhere": 0,
        "url": f"{connected.url}/documents/11/details",
    }
    assert "Erfundene Versicherung AG" in policy["passage"]
    assert letter["criteria"] == ["name_in_text"]
    assert letter["correspondent"] is None


def test_the_search_uses_names_without_amount_or_date_window(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client)

    suggestions(client, contract_id)

    asked = searches(connected)
    assert {"query": ["erfundene versicherung"]} in [
        {k: v for k, v in s.items() if k == "query"} for s in asked
    ]
    assert {"query": ["hausrat"]} in [
        {k: v for k, v in s.items() if k == "query"} for s in asked
    ]
    assert any(s.get("correspondent__id__in") == ["3"] for s in asked)
    for search in asked:
        assert not {"created__gte", "created__lte", "content__icontains"} & set(search)
        assert int(search["page_size"][0]) <= 25
    names = [r.path for r in connected.requests if "name__icontains" in r.path]
    assert names, "correspondents are looked up by name"


def test_the_contract_name_alone_finds_documents(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client, name="Erfundene Versicherung", provider=None)

    assert suggested_ids(client, contract_id) == [11, 12]


def test_documents_of_another_correspondent_are_not_suggested(
    client: TestClient, connected: FakePaperless
) -> None:
    serve(connected, UNRELATED)
    contract_id = new_contract(client)

    assert suggested_ids(client, contract_id) == []


def test_a_name_in_the_title_ranks_before_one_in_the_text(
    client: TestClient, connected: FakePaperless
) -> None:
    titled = found(
        15,
        "Erfundene Versicherung Nachtrag",
        "2025-01-01",
        correspondent=None,
        content="Nachtrag zum Vertrag",
    )
    serve(connected, LETTER, titled)
    contract_id = new_contract(client)

    listed = suggestions(client, contract_id)["suggestions"]

    assert [s["document_id"] for s in listed] == [15, 12]
    assert listed[0]["criteria"] == ["name_in_title"]


def test_documents_of_equal_rank_come_newest_first(
    client: TestClient, connected: FakePaperless
) -> None:
    older = found(16, "Alt", "2024-05-01", correspondent=3, content="Text")
    newer = found(17, "Neu", "2026-05-01", correspondent=3, content="Text")
    undated = found(18, "Ohne", None, correspondent=3, content="Text")
    serve(connected, older, undated, newer)
    contract_id = new_contract(client)

    assert suggested_ids(client, contract_id) == [17, 16, 18]


def test_chosen_tags_and_types_narrow_the_search(
    client: TestClient, connected: FakePaperless
) -> None:
    choose(client, tags=[6], document_types=[8])
    contract_id = new_contract(client)

    listed = suggestions(client, contract_id)["suggestions"]

    # The stand-in answers every search with all documents: the app checks again.
    assert [s["document_id"] for s in listed] == [11, 12]
    assert all("contract_document" in s["criteria"] for s in listed)
    asked = searches(connected)
    assert asked
    for search in asked:
        narrowing = {"tags__id__in", "document_type__id__in"} & set(search)
        assert len(narrowing) == 1
    assert any(s.get("tags__id__in") == ["6"] for s in asked)
    assert any(s.get("document_type__id__in") == ["8"] for s in asked)


def test_documents_without_a_chosen_tag_or_type_are_left_out(
    client: TestClient, connected: FakePaperless
) -> None:
    choose(client, tags=[6], document_types=[])
    contract_id = new_contract(client)

    assert suggested_ids(client, contract_id) == [12]


def test_excluded_receipt_tags_are_left_out_here_too(
    client: TestClient, connected: FakePaperless
) -> None:
    serve(connected, STATEMENT)
    contract_id = new_contract(client)
    assert suggested_ids(client, contract_id) == [14]
    assert (
        client.put(
            "/api/paperless/suggestion-settings", json={"excluded_tags": [4]}
        ).status_code
        == 200
    )

    assert suggested_ids(client, contract_id) == []
    assert all(s.get("tags__id__none") == ["4"] for s in searches(connected)[-3:])


def test_linked_documents_are_not_suggested_again(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client)
    link(client, contract_id, 11)

    assert suggested_ids(client, contract_id) == [12]


def test_documents_linked_elsewhere_are_shown_with_a_count(
    client: TestClient, connected: FakePaperless
) -> None:
    other = new_contract(client, name="Glas")
    link(client, other, 11)
    contract_id = new_contract(client)

    listed = suggestions(client, contract_id)["suggestions"]

    assert listed[0]["document_id"] == 11
    assert listed[0]["linked_elsewhere"] == 1


def test_suggestions_without_paperless_explain_why(
    client: TestClient, paperless: FakePaperless
) -> None:
    contract_id = new_contract(client)

    listed = suggestions(client, contract_id)

    assert listed == {"paperless": "paperless_disabled", "suggestions": []}
    assert paperless.requests == []


def test_a_failing_paperless_gives_a_notice(
    client: TestClient, connected: FakePaperless
) -> None:
    connected.routes["/api/documents/"] = Answer(status=500, body=b"{}")
    contract_id = new_contract(client)

    listed = suggestions(client, contract_id)

    assert listed == {"paperless": "paperless_unexpected_status", "suggestions": []}


def test_suggestions_for_a_missing_contract_are_refused(
    client: TestClient, connected: FakePaperless
) -> None:
    response = client.get("/api/contracts/999/document-suggestions")

    assert response.status_code == 404
    assert response.json()["detail"] == "contract_not_found"


def test_a_name_without_words_searches_nothing(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client, name="AG", provider="—")

    assert suggestions(client, contract_id) == {
        "paperless": "connected",
        "suggestions": [],
    }
    assert searches(connected) == []


# Field values from a linked document.


def test_a_linked_document_suggests_the_fields_it_states(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client)
    link(client, contract_id, 11)

    response = fields(client, contract_id, 11)

    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["document_id"] == 11
    assert body["title"] == "Versicherungsschein Hausrat"
    found_fields = body["fields"]
    assert found_fields["contract_number"]["status"] == "found"
    assert found_fields["contract_number"]["value"] == "HV-2026-00417"
    assert (
        "Versicherungsnummer: HV-2026-00417"
        in (found_fields["contract_number"]["passages"][0])
    )
    assert found_fields["start_date"]["value"] == "2026-03-01"
    assert found_fields["minimum_term"]["value"] == {"count": 12, "unit": "months"}
    assert found_fields["renewal"]["value"] == {
        "renewal": "fixed",
        "period": {"count": 12, "unit": "months"},
    }
    assert found_fields["notice_period"]["value"] == {"count": 3, "unit": "months"}
    assert found_fields["price"]["value"] == {
        "amount_minor": 749,
        "currency": "EUR",
        "currency_exponent": 2,
    }
    assert found_fields["payment_interval"]["value"] == "monthly"
    assert found_fields["end_date"] == {
        "status": "missing",
        "value": None,
        "passages": [],
    }
    asked = [
        r.path for r in connected.requests if r.path.startswith("/api/documents/11/")
    ]
    assert any("content" in path for path in asked)


def test_missing_and_ambiguous_fields_stay_empty_and_are_marked(
    client: TestClient, connected: FakePaperless
) -> None:
    conflicting = found(
        19,
        "Vertrag",
        "2026-01-01",
        correspondent=3,
        content="Vertragsbeginn: 01.04.2026\nVertragsbeginn: 15.04.2026\n",
    )
    serve(connected, conflicting)
    contract_id = new_contract(client)
    link(client, contract_id, 19)

    found_fields = fields(client, contract_id, 19).json()["fields"]

    assert found_fields["start_date"]["status"] == "ambiguous"
    assert found_fields["start_date"]["value"] is None
    assert len(found_fields["start_date"]["passages"]) == 2
    assert found_fields["notice_period"]["status"] == "missing"


def test_field_suggestions_save_nothing(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client)
    link(client, contract_id, 11)
    before = client.get("/api/contracts").json()

    assert fields(client, contract_id, 11).status_code == 200

    assert client.get("/api/contracts").json() == before


def test_fields_need_a_link_to_the_contract(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client)
    other = new_contract(client, name="Glas")
    link(client, other, 11)

    response = fields(client, contract_id, 11)

    assert response.status_code == 404
    assert response.json()["detail"] == "document_link_not_found"


def test_fields_of_a_missing_contract_are_refused(
    client: TestClient, connected: FakePaperless
) -> None:
    response = fields(client, 999, 11)

    assert response.status_code == 404
    assert response.json()["detail"] == "contract_not_found"


def test_fields_without_paperless_are_refused_with_the_reason(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client)
    link(client, contract_id, 11)
    client.put("/api/paperless", json={"enabled": False, "base_url": connected.url})

    response = fields(client, contract_id, 11)

    assert response.status_code == 409
    assert response.json()["detail"] == "paperless_disabled"


@pytest.mark.parametrize(
    ("answer", "status", "detail"),
    [
        (Answer(status=404, body=b"{}"), 404, "document_not_found"),
        (Answer(status=500, body=b"{}"), 502, "paperless_unexpected_status"),
        (
            Answer(body=json.dumps({"id": 11, "content": 5}).encode()),
            502,
            "paperless_invalid_response",
        ),
        (
            Answer(body=json.dumps({"id": 12, "content": "x"}).encode()),
            502,
            "paperless_invalid_response",
        ),
        (
            Answer(
                body=json.dumps({"id": 11, "content": "x" * (5 * 1024 * 1024)}).encode()
            ),
            502,
            "paperless_response_too_large",
        ),
    ],
)
def test_failing_document_reads_are_refused_clearly(
    client: TestClient,
    connected: FakePaperless,
    answer: Answer,
    status: int,
    detail: str,
) -> None:
    contract_id = new_contract(client)
    link(client, contract_id, 11)
    connected.matching.append(("content", answer))

    response = fields(client, contract_id, 11)

    assert response.status_code == status
    assert response.json()["detail"] == detail


def test_a_long_document_is_read_only_in_part(
    client: TestClient, connected: FakePaperless
) -> None:
    long = found(
        20,
        "Lang",
        "2026-01-01",
        correspondent=3,
        content="x" * 200_000 + "\nVertragsbeginn: 01.03.2026",
    )
    serve(connected, long)
    contract_id = new_contract(client)
    link(client, contract_id, 20)

    response = fields(client, contract_id, 20)

    assert response.status_code == 200
    assert response.json()["fields"]["start_date"]["status"] == "missing"


def test_nothing_of_the_document_reaches_the_logs(
    client: TestClient, connected: FakePaperless, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    contract_id = new_contract(client)
    link(client, contract_id, 11)

    suggestions(client, contract_id)
    fields(client, contract_id, 11)

    for secret in ("HV-2026-00417", "Versicherungsschein", "Erfundene", TOKEN):
        assert secret not in caplog.text


# Contracts keep working without Paperless and without documents.


def test_contracts_work_without_a_paperless_connection(
    engine: sa.Engine,
) -> None:
    app = create_app(database=engine)
    app.dependency_overrides[contracts.today] = lambda: TODAY
    plain = TestClient(app, base_url=BASE, headers={"Origin": BASE})
    created = plain.post("/api/contracts", json={"name": "Hausrat"})
    assert created.status_code == 201
    contract_id = created.json()["id"]

    changed = plain.put(
        f"/api/contracts/{contract_id}",
        json={"name": "Hausrat", "contract_number": "HV-1"},
    )

    assert changed.status_code == 200
    assert plain.get("/api/contracts").json()["items"][0]["document_count"] == 0
    assert (
        plain.get(f"/api/contracts/{contract_id}/document-suggestions").status_code
        == 404
    )


def test_a_contract_without_a_contract_document_is_listed_until_one_is_linked(
    client: TestClient, connected: FakePaperless
) -> None:
    contract_id = new_contract(client)

    def listed() -> list[int]:
        response = client.get("/api/missing-proof/obligations")
        assert response.status_code == 200
        return [c["id"] for c in response.json()["contracts"]]

    assert listed() == [contract_id]
    link(client, contract_id, 12, kind="other")
    assert listed() == [contract_id]

    link(client, contract_id, 11)

    assert listed() == []


def test_names_with_umlauts_are_searched_as_written(
    client: TestClient, connected: FakePaperless
) -> None:
    CORRESPONDENTS[7] = "Erfundene Gebäudeversicherung"
    try:
        policy = found(21, "Police", "2026-01-01", correspondent=7, content="Text")
        serve(connected, policy)
        contract_id = new_contract(
            client, name="Wohngebäude", provider="Erfundene Gebäudeversicherung AG"
        )

        assert suggested_ids(client, contract_id) == [21]
    finally:
        del CORRESPONDENTS[7]
    asked = searches(connected)
    assert {"erfundene gebäudeversicherung", "wohngebäude"} <= {
        s["query"][0] for s in asked if "query" in s
    }
