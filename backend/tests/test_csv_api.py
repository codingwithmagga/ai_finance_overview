"""Profiles, and CSV files from upload to the encrypted database."""

import base64

import pytest
import sqlalchemy as sa
from camt_documents import OWN_IBAN, document, entry, report
from conftest import MemoryKeyStore
from csv_documents import HEADER, export, profile, row, table
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.models import Transaction, current_transactions
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"

RENT = row("-950,00", "01.03.2026", "Hausverwaltung Muster", purpose="Miete")
BAKERY = row("-4,20", "03.03.2026", "Bäckerei Körnchen")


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
    response = client.post(
        "/api/accounts", json={"name": "Invented account", "type": "checking"}
    )
    return response.json()["id"]


def encoded(data: bytes) -> str:
    return base64.b64encode(data).decode()


def definition(**changes: object) -> dict:
    return profile(**changes).model_dump(mode="json")


def save(
    client: TestClient,
    data: bytes | None = None,
    name: str = "Invented bank",
    **changes: object,
):
    return client.post(
        "/api/csv/profiles",
        json={
            "name": name,
            "profile": definition(**changes),
            "content": encoded(export(RENT) if data is None else data),
        },
    )


def upload(
    data: bytes,
    account_id: int | None = None,
    file_name: str = "Umsaetze.CSV",
    **extra: object,
) -> dict:
    return {
        "file_name": file_name,
        "content": encoded(data),
        "account_id": account_id,
    } | extra


def preview(client: TestClient, data: bytes, account_id: int, **extra: object):
    return client.post("/api/imports/preview", json=upload(data, account_id, **extra))


def import_file(
    client: TestClient,
    data: bytes,
    account_id: int,
    decisions: tuple = (),
    **extra: object,
):
    shown = preview(client, data, account_id, **extra).json()
    body = upload(
        data, account_id, token=shown["token"], decisions=list(decisions), **extra
    )
    return client.post("/api/imports", json=body)


def stored(engine: sa.Engine) -> list[Transaction]:
    with Session(engine) as session:
        query = sa.select(Transaction).where(current_transactions())
        return list(session.scalars(query.order_by(Transaction.id)))


def test_saved_profiles_are_listed(client: TestClient) -> None:
    created = save(client, name="  Invented bank  ")

    assert created.status_code == 201, created.json()
    assert created.json() == {
        "id": 1,
        "name": "Invented bank",
        "profile": definition(),
    }
    assert client.get("/api/csv/profiles").json() == [created.json()]


def test_a_profile_can_be_deleted(client: TestClient) -> None:
    profile_id = save(client).json()["id"]

    assert client.delete(f"/api/csv/profiles/{profile_id}").status_code == 204
    assert client.get("/api/csv/profiles").json() == []
    response = client.delete(f"/api/csv/profiles/{profile_id}")
    assert (response.status_code, response.json()["detail"]) == (
        404,
        "profile_not_found",
    )


@pytest.mark.parametrize(
    ("data", "problem", "line", "column"),
    [
        (export(row("1.50")), "invalid_amount", 2, 6),
        (export(row(day="2026-03-01")), "invalid_date", 2, 1),
        (table(HEADER[:-1]).encode(), "header_not_found", None, None),
        (b"\r\n", "empty_file", None, None),
    ],
)
def test_a_profile_that_does_not_read_its_file_is_not_saved(
    client: TestClient, data: bytes, problem: str, line: int, column: int
) -> None:
    response = save(client, data)

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert (detail["code"], detail["problem"]) == ("invalid_file", problem)
    location = detail["location"]
    assert (location["line"], location["column"]) == (line, column)
    assert client.get("/api/csv/profiles").json() == []


@pytest.mark.parametrize(
    "changes",
    [{"name": " "}, {"name": "a\nb"}, {"extra": 1}, {"profile": {"delimiter": ";"}}],
)
def test_invalid_profile_requests(client: TestClient, changes: dict) -> None:
    body = {
        "name": "Invented",
        "profile": definition(),
        "content": encoded(export(RENT)),
    }

    response = client.post("/api/csv/profiles", json=body | changes)

    assert response.status_code == 422
    assert "Körnchen" not in response.text


def test_inspection_shows_the_first_rows(client: TestClient) -> None:
    data = ("Konto;123\r\n" + table(HEADER, BAKERY)).encode("cp1252")

    response = client.post("/api/csv/inspect", json={"content": encoded(data)})

    assert response.status_code == 200, response.json()
    assert response.json() == {
        "encoding": "windows-1252",
        "delimiter": ";",
        "sheets": [],
        "sheet": None,
        "rows": [
            {"line": 1, "fields": ["Konto", "123"]},
            {"line": 2, "fields": list(HEADER)},
            {"line": 3, "fields": list(BAKERY)},
        ],
    }


def test_inspection_with_chosen_settings(client: TestClient) -> None:
    body = {"content": encoded(b"a;b\r\n1;2\r\n"), "delimiter": ","}

    response = client.post("/api/csv/inspect", json=body)

    assert response.json()["delimiter"] == ","
    assert response.json()["encoding"] == "utf-8"


def test_inspection_of_an_unreadable_file(client: TestClient) -> None:
    body = {"content": encoded(export(BAKERY)), "encoding": "utf-16"}

    response = client.post("/api/csv/inspect", json=body)

    assert response.status_code == 422
    assert response.json()["detail"]["problem"] == "invalid_encoding"


def test_import_through_the_detected_profile(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    profile_id = save(client).json()["id"]
    data = export(RENT, BAKERY, BAKERY)

    shown = preview(client, data, account).json()
    response = import_file(client, data, account, profile_id=profile_id)

    assert shown["profile_id"] == profile_id
    assert shown["counts"] == {"new": 3, "present": 0, "uncertain": 0, "pending": 0}
    assert shown["balances"][0]["status"] == "not_verifiable"
    assert response.status_code == 201, response.json()
    assert response.json()["source_format"] == "csv"
    assert [t.amount.amount_minor for t in stored(engine)] == [-95000, -420, -420]


def test_importing_again_changes_nothing(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    save(client)
    data = export(RENT, BAKERY, BAKERY)
    import_file(client, data, account)

    again = import_file(client, data, account)

    assert again.json()["detail"] == "nothing_to_import"
    assert len(stored(engine)) == 3


def test_an_unknown_file_needs_a_profile(client: TestClient, account: int) -> None:
    response = preview(client, export(RENT), account)

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "profile_required",
    )


def test_a_changed_header_matches_no_profile(client: TestClient, account: int) -> None:
    profile_id = save(client).json()["id"]
    changed = table((*HEADER, "Neu"), (*RENT, "")).encode()

    detected = preview(client, changed, account)
    chosen = preview(client, changed, account, profile_id=profile_id)

    assert detected.json()["detail"] == "profile_required"
    assert chosen.json()["detail"]["problem"] == "header_not_found"


def test_several_matching_profiles_are_the_users_choice(
    client: TestClient, account: int
) -> None:
    save(client)
    second = save(client, name="Another", decimal_separator=",").json()["id"]

    detected = preview(client, export(RENT), account)
    chosen = preview(client, export(RENT), account, profile_id=second)

    assert (detected.status_code, detected.json()["detail"]) == (
        409,
        "several_profiles",
    )
    assert chosen.json()["profile_id"] == second


def test_a_chosen_profile_that_is_gone(client: TestClient, account: int) -> None:
    response = preview(client, export(RENT), account, profile_id=99)

    assert (response.status_code, response.json()["detail"]) == (
        404,
        "profile_not_found",
    )


def test_a_bad_row_fails_the_whole_import(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    save(client)

    response = preview(client, export(RENT, row("viel")), account)

    detail = response.json()["detail"]
    assert detail["problem"] == "invalid_amount"
    assert (detail["location"]["line"], detail["location"]["column"]) == (3, 6)
    assert "viel" not in response.text
    assert stored(engine) == []


def test_another_profile_outdates_the_preview(client: TestClient, account: int) -> None:
    first = save(client).json()["id"]
    # Reads the same file, but with the other direction.
    second = save(
        client,
        name="Another",
        amount={"kind": "signed", "column": "Betrag", "positive_is_outgoing": True},
    ).json()["id"]
    data = export(RENT)
    token = preview(client, data, account, profile_id=first).json()["token"]

    body = upload(data, account, token=token, decisions=[], profile_id=second)
    response = client.post("/api/imports", json=body)

    assert response.json()["detail"] == "preview_outdated"


CAMT = document(
    report(
        entry("950.00", day=1, name="Hausverwaltung Muster", reference="R-RENT"),
        entry("4.20", day=3, name="Bäckerei Körnchen", reference="R-BREAD"),
    )
)
# The same two transactions, worded differently.
SAME_AS_CAMT = export(
    row("-950,00", "01.01.2026", "HAUSVERWALTUNG", purpose="Dauerauftrag Miete"),
    row("-4,20", "05.01.2026", "Körnchen", purpose="Karte"),
)


def assert_uncertain_with_one_candidate_each(shown: dict) -> None:
    assert shown["counts"] == {"new": 0, "present": 0, "uncertain": 2, "pending": 0}
    assert [len(e["candidates"]) for e in shown["entries"]] == [1, 1]


def test_csv_after_camt_asks_instead_of_duplicating(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    save(client)
    import_file(client, CAMT, account, file_name="invented-camt")

    shown = preview(client, SAME_AS_CAMT, account).json()
    unanswered = import_file(client, SAME_AS_CAMT, account)

    assert_uncertain_with_one_candidate_each(shown)
    assert unanswered.json()["detail"] == "invalid_decisions"
    decisions = tuple(
        {"position": e["position"], "same_as": e["candidates"][0]["id"]}
        for e in shown["entries"]
    )
    assert import_file(client, SAME_AS_CAMT, account, decisions).status_code == 201
    assert len(stored(engine)) == 2


def test_camt_after_csv_asks_instead_of_duplicating(
    client: TestClient, account: int
) -> None:
    save(client)
    import_file(client, SAME_AS_CAMT, account)

    shown = preview(client, CAMT, account, file_name="invented-camt").json()

    assert_uncertain_with_one_candidate_each(shown)


def test_account_is_found_by_an_iban_column(client: TestClient, account: int) -> None:
    columns = {"booking_date": "Buchungstag", "account_iban": "IBAN"}
    data = export(row(iban=OWN_IBAN))
    save(client, data, columns=columns)
    import_file(client, data, account)

    shown = preview(client, export(row("-1", iban=OWN_IBAN)), None)

    assert shown.status_code == 200, shown.json()
    assert shown.json()["account_id"] == account


def test_pending_rows_do_not_stay(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    columns = {"booking_date": "Buchungstag"}
    status = {"column": "IBAN", "booked": "", "pending": "vorgemerkt"}
    save(client, export(row()), columns=columns, status=status)
    import_file(client, export(row("-7", day="", iban="vorgemerkt")), account)
    assert [t.status.value for t in stored(engine)] == ["pending"]

    import_file(client, export(row("-7")), account)

    assert [t.status.value for t in stored(engine)] == ["booked"]


@pytest.mark.parametrize("data", [b"\r\n", b"  "])
def test_an_empty_file_is_refused(
    client: TestClient, account: int, data: bytes
) -> None:
    response = preview(client, data, account)

    assert response.json()["detail"]["problem"] == "empty_file"


def test_files_not_named_csv_are_read_as_camt(client: TestClient, account: int) -> None:
    save(client)

    response = preview(client, export(RENT), account, file_name="export.xml")

    assert response.json()["detail"]["problem"] == "not_well_formed"
