"""Search, filters, totals, details, and notes of the transaction list."""

import logging

import pytest
import sqlalchemy as sa
from camt_documents import entry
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

from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
DOLLARS = entry("10.00", day=7, name="Invented Diner", currency="USD")
UMLAUT = entry("12.00", day=8, name="Müller &amp; Söhne", purpose="100% Schönheit_1")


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


@pytest.fixture
def filled(client: TestClient, account: int) -> int:
    run_import(
        client,
        statement(RENT, SALARY, BAKERY, BOOKS, FUEL, PENDING, DOLLARS, UMLAUT),
        account,
    )
    return account


def search(client: TestClient, **body: object) -> dict:
    response = client.post("/api/transactions/search", json=body)
    assert response.status_code == 200, response.json()
    return response.json()


def counterparties(result: dict) -> list[str]:
    return [item["counterparty_name"] for item in result["items"]]


def test_empty_database_gives_an_empty_result(client: TestClient) -> None:
    assert search(client) == {
        "items": [],
        "matching_count": 0,
        "totals": [],
        "pending_count": 0,
        "transfer_count": 0,
        "asset_movement_count": 0,
    }


def test_lists_newest_first_by_default(client: TestClient, filled: int) -> None:
    result = search(client)

    assert result["matching_count"] == 8
    assert counterparties(result)[:2] == ["Müller & Söhne", "Invented Diner"]
    # Pending entries have no booking date and come last.
    assert counterparties(result)[-1] == "Café Müßiggang"


def test_totals_are_separate_per_currency_and_leave_out_pending(
    client: TestClient, filled: int
) -> None:
    result = search(client)

    assert result["pending_count"] == 1
    assert result["totals"] == [
        {
            "currency": "EUR",
            "currency_exponent": 2,
            "income_minor": 285000,
            "expense_minor": -(95000 + 420 + 1990 + 6000 + 1200),
            "booked_count": 6,
        },
        {
            "currency": "USD",
            "currency_exponent": 2,
            "income_minor": 0,
            "expense_minor": -1000,
            "booked_count": 1,
        },
    ]


def test_totals_cover_all_pages_and_match_the_filter(
    client: TestClient, filled: int
) -> None:
    result = search(client, page_size=1, direction="expense", currency="EUR")

    assert len(result["items"]) == 1
    assert result["matching_count"] == 6
    assert result["totals"][0]["expense_minor"] == -(95000 + 420 + 1990 + 6000 + 1200)
    assert result["totals"][0]["income_minor"] == 0


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"text": "buchladen"}, ["Buchladen Eselsohr"]),
        ({"text": "MÜLLER söhne"}, ["Müller & Söhne"]),
        ({"text": "gehalt beispiel"}, ["Beispiel AG"]),
        ({"text": "R-PAY"}, ["Beispiel AG"]),
        ({"text": "100%"}, ["Müller & Söhne"]),
        ({"text": "_1"}, ["Müller & Söhne"]),
        ({"text": "%"}, ["Müller & Söhne"]),
        ({"text": "'; DROP TABLE transactions; --"}, []),
        ({"text": "nothing like this"}, []),
        ({"status": "pending"}, ["Café Müßiggang"]),
        ({"direction": "income"}, ["Beispiel AG"]),
        (
            {"booked_from": "2026-01-04", "booked_to": "2026-01-05"},
            ["Tankstelle Nord", "Buchladen Eselsohr"],
        ),
        ({"currency": "USD"}, ["Invented Diner"]),
        (
            {"currency": "EUR", "min_amount": "50", "max_amount": "1000"},
            ["Tankstelle Nord", "Hausverwaltung Muster"],
        ),
        (
            {"currency": "EUR", "min_amount": "2850.00", "max_amount": "2850"},
            ["Beispiel AG"],
        ),
        (
            {
                "text": "tankstelle",
                "direction": "expense",
                "currency": "EUR",
                "max_amount": "60",
            },
            ["Tankstelle Nord"],
        ),
        ({"text": "tankstelle", "direction": "income"}, []),
    ],
)
def test_filters_and_search_combine(
    client: TestClient, filled: int, filters: dict, expected: list[str]
) -> None:
    result = search(client, **filters)

    assert counterparties(result) == expected
    assert result["matching_count"] == len(expected)


def test_account_filter(client: TestClient, filled: int) -> None:
    other = new_account(client, "Second")
    run_import(client, statement(BAKERY, iban=None), other)

    assert search(client, account_ids=[other])["matching_count"] == 1
    assert search(client, account_ids=[filled, other])["matching_count"] == 9
    assert search(client, account_ids=[999])["matching_count"] == 0


@pytest.mark.parametrize(
    ("sort", "order", "first"),
    [
        ("amount", "ascending", "Hausverwaltung Muster"),
        ("amount", "descending", "Beispiel AG"),
        ("counterparty", "ascending", "Beispiel AG"),
        ("counterparty", "descending", "Tankstelle Nord"),
        ("booking_date", "ascending", "Hausverwaltung Muster"),
    ],
)
def test_sorting(
    client: TestClient, filled: int, sort: str, order: str, first: str
) -> None:
    result = search(client, sort=sort, order=order, status="booked", currency="EUR")

    assert counterparties(result)[0] == first


def test_pages_are_complete_and_do_not_overlap(client: TestClient, filled: int) -> None:
    pages = [search(client, page=n, page_size=3) for n in (1, 2, 3)]

    assert [len(p["items"]) for p in pages] == [3, 3, 2]
    ids = [item["id"] for p in pages for item in p["items"]]
    assert len(set(ids)) == 8
    assert all(p["matching_count"] == 8 for p in pages)


def test_page_beyond_the_end_is_empty_but_still_counts(
    client: TestClient, filled: int
) -> None:
    result = search(client, page=4, page_size=3)

    assert result["items"] == []
    assert result["matching_count"] == 8
    assert len(result["totals"]) == 2


@pytest.mark.parametrize(
    "body",
    [
        {"page": 0},
        {"page_size": 0},
        {"page_size": 101},
        {"page": 1.5},
        {"sort": "purpose"},
        {"unknown": 1},
        {"booked_from": "2026-02-01", "booked_to": "2026-01-01"},
        {"min_amount": "5"},
        {"currency": "EUR", "min_amount": "-5"},
        {"currency": "EUR", "min_amount": "1.234"},
        {"currency": "EUR", "min_amount": "abc"},
        {"currency": "EUR", "min_amount": "9", "max_amount": "5"},
        {"currency": "XXX"},
        {"text": "x" * 201},
        {"text": " ".join(f"w{n}" for n in range(11))},
        {"account_ids": [0]},
    ],
)
def test_invalid_searches_are_rejected(client: TestClient, body: dict) -> None:
    response = client.post("/api/transactions/search", json=body)

    assert response.status_code == 422


def test_search_terms_are_not_logged_or_echoed(
    client: TestClient, filled: int, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    secret = "geheim-suchwort"  # noqa: S105

    search(client, text=secret)
    rejected = client.post("/api/transactions/search", json={"text": secret, "page": 0})

    assert secret not in rejected.text
    assert secret not in caplog.text


def test_search_cannot_be_made_with_get(client: TestClient) -> None:
    assert client.get("/api/transactions/search?text=x").status_code == 422


def test_details_show_origin_and_every_purpose_line(
    client: TestClient, account: int
) -> None:
    lines = entry(
        "5.00", name="Multi", purpose="Zeile eins\nZeile zwei", reference="B-1"
    )
    run_import(client, statement(lines), account)
    item = search(client)["items"][0]

    detail = client.get(f"/api/transactions/{item['id']}").json()

    assert detail["purpose_lines"] == ["Zeile eins", "Zeile zwei"]
    assert detail["bank_reference"] == "B-1"
    assert detail["import_origin"]["source_name"] == "invented-statement"
    assert detail["import_origin"]["source_format"] == "camt.052"


def test_purchase_through_a_payment_service_names_its_merchant(
    client: TestClient, account: int
) -> None:
    purchase = entry(
        "9.99",
        name="Invented Pay",
        purpose="PP.1234.PP . Ihr Einkauf bei Beispiel\nStreaming GmbH",
    )
    plain = entry("5.00", day=2, name="Bäckerei Krume", purpose="Brötchen")
    run_import(client, statement(purchase, plain), account)
    items = {item["counterparty_name"]: item for item in search(client)["items"]}

    detail = client.get(f"/api/transactions/{items['Invented Pay']['id']}").json()

    assert items["Invented Pay"]["merchant"] == "Beispiel Streaming GmbH"
    assert detail["merchant"] == "Beispiel Streaming GmbH"
    assert items["Bäckerei Krume"]["merchant"] is None


def test_unknown_transaction_is_not_found(client: TestClient) -> None:
    assert client.get("/api/transactions/5").status_code == 404
    assert client.put("/api/transactions/5/note", json={"note": "x"}).status_code == 404


def test_note_is_saved_found_by_search_and_removed(
    client: TestClient, filled: int
) -> None:
    item = search(client, text="buchladen")["items"][0]
    path = f"/api/transactions/{item['id']}/note"

    saved = client.put(path, json={"note": "  Geschenk für Anna  "})

    assert saved.json()["note"] == "Geschenk für Anna"
    found = search(client, text="anna")
    assert counterparties(found) == ["Buchladen Eselsohr"]
    assert found["items"][0]["note"] == "Geschenk für Anna"
    assert client.put(path, json={"note": "   "}).json()["note"] is None
    assert search(client, text="anna")["items"] == []


@pytest.mark.parametrize("note", ["x" * 2001, "a\x00b", 5])
def test_invalid_notes_are_rejected(
    client: TestClient, filled: int, note: object
) -> None:
    item = search(client)["items"][0]

    response = client.put(f"/api/transactions/{item['id']}/note", json={"note": note})

    assert response.status_code == 422


def test_note_may_hold_line_breaks(client: TestClient, filled: int) -> None:
    item = search(client)["items"][0]

    response = client.put(
        f"/api/transactions/{item['id']}/note", json={"note": "eins\nzwei"}
    )

    assert response.json()["note"] == "eins\nzwei"


def test_notes_survive_repeated_and_overlapping_imports(
    client: TestClient, account: int
) -> None:
    run_import(client, statement(RENT, BOOKS), account)
    books = search(client, text="buchladen")["items"][0]["id"]
    client.put(f"/api/transactions/{books}/note", json={"note": "bleibt"})

    run_import(client, statement(BOOKS, FUEL), account)

    result = search(client, text="buchladen")
    assert [(i["id"], i["note"]) for i in result["items"]] == [(books, "bleibt")]
    assert result["matching_count"] == 1


def test_note_survives_undoing_the_first_import_when_a_later_one_holds_it(
    client: TestClient, account: int
) -> None:
    first = run_import(client, statement(RENT, BOOKS), account)
    run_import(client, statement(BOOKS, FUEL), account)
    books = search(client, text="buchladen")["items"][0]["id"]
    client.put(f"/api/transactions/{books}/note", json={"note": "bleibt"})

    assert undo(client, first["id"]).status_code == 204

    assert search(client, text="buchladen")["items"][0]["note"] == "bleibt"


def test_note_counts_as_a_manual_change_for_undo(
    client: TestClient, account: int
) -> None:
    done = run_import(client, statement(RENT), account)
    item = search(client)["items"][0]
    client.put(f"/api/transactions/{item['id']}/note", json={"note": "x"})

    assert undo(client, done["id"]).status_code == 409
    assert undo(client, done["id"], discard_manual_changes=True).status_code == 204


def test_undone_imports_disappear_from_the_list(
    client: TestClient, account: int
) -> None:
    done = run_import(client, statement(RENT), account)
    undo(client, done["id"])

    assert search(client)["matching_count"] == 0
    assert client.get("/api/transactions/1").status_code == 404
