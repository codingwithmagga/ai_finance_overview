"""Credit card spreadsheets from upload to the encrypted database."""

import base64
from datetime import date

import pytest
import sqlalchemy as sa
from camt_documents import entry
from conftest import MemoryKeyStore
from csv_documents import export, row
from fastapi.testclient import TestClient
from test_csv_api import save as save_csv_profile
from test_imports_api import new_account, run_import, statement
from test_xlsx_parser import card_profile
from xlsx_documents import card_export, card_row, workbook

from finance_overview import imports
from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
GIRO_IBAN = "DE00000000000000000001"
FILE_NAME = "transactions.XLSX"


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
def card(client: TestClient) -> int:
    response = client.post(
        "/api/accounts", json={"name": "Invented card", "type": "credit_card"}
    )
    return response.json()["id"]


def encoded(data: bytes) -> str:
    return base64.b64encode(data).decode()


def save(client: TestClient, data: bytes, name: str = "Invented card bank"):
    return client.post(
        "/api/csv/profiles",
        json={
            "name": name,
            "profile": card_profile().model_dump(mode="json"),
            "content": encoded(data),
        },
    )


def upload(data: bytes, account_id: int, **extra: object) -> dict:
    return {
        "file_name": FILE_NAME,
        "content": encoded(data),
        "account_id": account_id,
    } | extra


def import_card(client: TestClient, data: bytes, account_id: int) -> dict:
    shown = client.post("/api/imports/preview", json=upload(data, account_id))
    assert shown.status_code == 200, shown.json()
    body = upload(data, account_id, token=shown.json()["token"], decisions=[])
    response = client.post("/api/imports", json=body)
    assert response.status_code == 201, response.json()
    return response.json()


def search(client: TestClient, **body: object) -> dict:
    response = client.post("/api/transactions/search", json=body)
    assert response.status_code == 200, response.json()
    return response.json()


def detect(client: TestClient) -> dict:
    return client.post("/api/transfers/detect").json()


def settlement(amount: str, day: int) -> str:
    return entry(
        amount, "DBIT", day=day, name="Invented Card Bank", purpose="Ausgleich"
    )


@pytest.fixture
def saved(client: TestClient) -> None:
    assert save(client, card_export(card_row())).status_code == 201


def test_preview_and_import_keep_the_card_details(
    client: TestClient, card: int, saved: None
) -> None:
    data = card_export(
        card_row(purchase="30.4.2026", booked="4.5.2026"),
        card_row(text="Test3", original="-100,00", rate="1,09", currency="USD",
                 amount="-91,74"),
    )  # fmt: skip

    shown = client.post("/api/imports/preview", json=upload(data, card)).json()
    first, foreign = (one["transaction"] for one in shown["entries"])
    assert first["purchase_date"] == "2026-04-30"
    assert foreign["original_amount_minor"] == -10000
    assert foreign["original_currency"] == "USD"
    assert foreign["original_currency_exponent"] == 2
    assert shown["profile_id"] is not None

    import_card(client, data, card)

    items = search(client, sort="booking_date", order="ascending")["items"]
    by_text = {item["counterparty_name"]: item for item in items}
    assert by_text["Test2"]["purchase_date"] == "2026-04-30"
    assert by_text["Test2"]["booking_date"] == "2026-05-04"
    assert (by_text["Test3"]["amount_minor"], by_text["Test3"]["currency"]) == (
        -9174,
        "EUR",
    )
    assert by_text["Test3"]["original_amount_minor"] == -10000
    assert by_text["Test3"]["original_currency"] == "USD"


def test_importing_the_same_export_twice_changes_nothing(
    client: TestClient, card: int, saved: None
) -> None:
    data = card_export(card_row(), card_row(text="Test3", amount="-5,00",
                                            original="-5,00"))  # fmt: skip
    import_card(client, data, card)
    before = search(client)

    shown = client.post("/api/imports/preview", json=upload(data, card)).json()

    assert shown["counts"]["new"] == 0 and shown["counts"]["present"] == 2
    assert search(client) == before


def test_two_identical_purchases_both_survive(
    client: TestClient, card: int, saved: None
) -> None:
    import_card(client, card_export(card_row(), card_row()), card)

    assert search(client)["matching_count"] == 2


def test_purchases_count_once_and_the_settlement_does_not_count_again(
    client: TestClient, card: int, saved: None
) -> None:
    giro = new_account(client, "Invented giro")
    run_import(client, statement(settlement("350.00", 20), iban=GIRO_IBAN), giro)
    import_card(
        client,
        card_export(
            card_row(text="Shop A", original="-200,00", amount="-200,00",
                     booked="10.5.2026"),
            card_row(text="Shop B", original="-150,00", amount="-150,00",
                     booked="12.5.2026"),
            card_row(kind="Zahlung", text="Ausgleich", original="350,00",
                     amount="350,00", booked="21.1.2026"),
        ),
        card,
    )  # fmt: skip

    suggestions = detect(client)["suggestions"]
    assert [one["certainty"] for one in suggestions] == ["unconfirmed"]
    pair = [suggestions[0]["outgoing"]["id"], suggestions[0]["incoming"]["id"]]
    linked = client.post("/api/transfers", json={"transaction_ids": pair})
    assert linked.status_code == 201

    (total,) = search(client)["totals"]
    assert (total["income_minor"], total["expense_minor"]) == (0, -35000)
    assert search(client)["transfer_count"] == 2


def test_a_partial_settlement_is_a_transfer_of_its_own_amount(
    client: TestClient, card: int, saved: None
) -> None:
    giro = new_account(client, "Invented giro")
    run_import(client, statement(settlement("100.00", 20), iban=GIRO_IBAN), giro)
    import_card(
        client,
        card_export(
            card_row(text="Shop A", original="-500,00", amount="-500,00"),
            card_row(kind="Zahlung", original="100,00", amount="100,00",
                     booked="21.1.2026"),
        ),
        card,
    )  # fmt: skip

    (suggestion,) = detect(client)["suggestions"]

    assert suggestion["outgoing"]["amount_minor"] == -10000
    assert suggestion["incoming"]["amount_minor"] == 10000


def test_a_refund_is_not_taken_for_a_settlement_without_a_matching_debit(
    client: TestClient, card: int, saved: None
) -> None:
    giro = new_account(client, "Invented giro")
    run_import(client, statement(settlement("350.00", 20), iban=GIRO_IBAN), giro)
    import_card(
        client, card_export(card_row(kind="Erstattung", original="20,00",
                                     amount="20,00")), card
    )  # fmt: skip

    assert detect(client) == {"linked": 0, "suggestions": []}
    (total,) = search(client)["totals"]
    assert total["income_minor"] == 2000


def test_cash_withdrawals_and_fees_are_found_by_their_type(
    client: TestClient, card: int, saved: None
) -> None:
    import_card(
        client,
        card_export(
            card_row(kind="Bargeld", original="-50,00", amount="-50,00"),
            card_row(kind="Gebühr", original="-3,00", amount="-3,00"),
        ),
        card,
    )

    found = search(client, text="bargeld")

    assert [item["amount_minor"] for item in found["items"]] == [-5000]


def test_a_csv_profile_never_reads_a_spreadsheet(client: TestClient, card: int) -> None:
    assert save_csv_profile(client, export(row())).status_code == 201

    response = client.post(
        "/api/imports/preview", json=upload(card_export(card_row()), card)
    )

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "profile_required",
    )
    chosen = client.post(
        "/api/imports/preview",
        json=upload(card_export(card_row()), card, profile_id=1),
    )
    assert (chosen.status_code, chosen.json()["detail"]) == (
        404,
        "profile_not_found",
    )


def test_a_spreadsheet_without_a_profile_asks_for_one(
    client: TestClient, card: int
) -> None:
    response = client.post(
        "/api/imports/preview", json=upload(card_export(card_row()), card)
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "profile_required"


def test_a_profile_is_saved_only_if_it_reads_the_file(client: TestClient) -> None:
    response = save(client, workbook({"transactions": [("A", "B")]}))

    assert response.status_code == 422
    assert response.json()["detail"]["problem"] == "header_not_found"
    assert client.get("/api/csv/profiles").json() == []


def test_inspection_names_the_sheets(client: TestClient) -> None:
    data = workbook({"first": [("A",)], "transactions": [("B", "C")]})

    response = client.post(
        "/api/csv/inspect", json={"content": encoded(data), "sheet": "transactions"}
    )

    assert response.status_code == 200, response.json()
    body = response.json()
    assert body["sheets"] == ["first", "transactions"]
    assert body["sheet"] == "transactions"
    assert body["encoding"] is None and body["delimiter"] is None
    assert body["rows"] == [{"line": 1, "fields": ["B", "C"]}]


def test_inspection_of_a_missing_sheet_is_refused(client: TestClient) -> None:
    data = workbook({"first": [("A",)]})

    response = client.post(
        "/api/csv/inspect", json={"content": encoded(data), "sheet": "other"}
    )

    assert response.status_code == 422
    assert response.json()["detail"]["problem"] == "sheet_not_found"


def test_an_unreadable_row_fails_the_import_with_its_location(
    client: TestClient, card: int, saved: None
) -> None:
    data = card_export(card_row(), card_row(amount="viel"))

    response = client.post("/api/imports/preview", json=upload(data, card))

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["problem"] == "invalid_amount"
    assert detail["location"]["line"] == 3
    assert "viel" not in response.text


@pytest.fixture
def on_day(client: TestClient):
    """Sets the day on which files are imported."""

    def set_day(day: date) -> None:
        client.app.dependency_overrides[imports.today] = lambda: day

    set_day(date(2026, 7, 10))
    return set_day


def preview_months(client: TestClient, data: bytes, account_id: int) -> list[str]:
    response = client.post("/api/imports/preview", json=upload(data, account_id))
    assert response.status_code == 200, response.json()
    return response.json()["months"]


def import_month(client: TestClient, data: bytes, account_id: int, month: object):
    shown = client.post("/api/imports/preview", json=upload(data, account_id)).json()
    body = upload(data, account_id, token=shown["token"], decisions=[], month=month)
    return client.post("/api/imports", json=body)


def covered(client: TestClient) -> tuple[list[dict], list[dict]]:
    (view,) = client.get("/api/accounts/coverage").json()
    return view["periods"], view["gaps"]


MAY = card_export(card_row(purchase="4.5.2026", booked="5.5.2026"))
JUNE = card_export(card_row(purchase="8.6.2026", booked="9.6.2026"))


def test_monthly_exports_with_their_month_leave_no_gap(
    client: TestClient, card: int, saved: None, on_day
) -> None:
    assert import_month(client, MAY, card, "2026-05").status_code == 201
    assert import_month(client, JUNE, card, "2026-06").status_code == 201

    assert covered(client) == ([{"start": "2026-05-01", "end": "2026-06-30"}], [])


def test_without_a_month_the_booking_dates_count(
    client: TestClient, card: int, saved: None, on_day
) -> None:
    import_card(client, MAY, card)

    assert covered(client)[0] == [{"start": "2026-05-05", "end": "2026-05-05"}]


def test_month_of_the_file_does_not_cover_the_month_of_late_bookings(
    client: TestClient, card: int, saved: None, on_day
) -> None:
    data = card_export(card_row(purchase="30.4.2026", booked="4.5.2026"))
    assert preview_months(client, data, card) == ["2026-04", "2026-05"]

    assert import_month(client, data, card, "2026-04").status_code == 201

    assert covered(client)[0] == [{"start": "2026-04-01", "end": "2026-04-30"}]


def test_running_month_is_covered_up_to_the_day_before_the_import(
    client: TestClient, card: int, saved: None, on_day
) -> None:
    on_day(date(2026, 5, 31))

    assert import_month(client, MAY, card, "2026-05").status_code == 201

    assert covered(client)[0] == [{"start": "2026-05-01", "end": "2026-05-30"}]


def test_month_that_only_begins_today_is_not_offered(
    client: TestClient, card: int, saved: None, on_day
) -> None:
    on_day(date(2026, 5, 1))

    assert preview_months(client, MAY, card) == []


def test_month_that_the_file_does_not_touch_is_refused(
    client: TestClient, card: int, saved: None, on_day
) -> None:
    response = import_month(client, MAY, card, "2026-06")

    assert (response.status_code, response.json()) == (
        422,
        {"detail": "invalid_month"},
    )
    assert client.get("/api/imports").json() == []


@pytest.mark.parametrize("month", ["2026-13", "2026-5", "2026-05-01", "", 5])
def test_malformed_month_is_refused(
    client: TestClient, card: int, saved: None, on_day, month: object
) -> None:
    assert import_month(client, MAY, card, month).status_code == 422


def test_file_read_without_a_profile_offers_no_month(
    client: TestClient, card: int, on_day
) -> None:
    data = statement(settlement("10.00", 5))
    shown = client.post(
        "/api/imports/preview", json=upload(data, card) | {"file_name": "a.xml"}
    )

    assert shown.status_code == 200, shown.json()
    assert shown.json()["months"] == []
