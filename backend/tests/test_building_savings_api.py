"""Building savings accounts: their terms, their CSV, and the computed balance."""

import base64
from datetime import date

import pytest
import sqlalchemy as sa
from camt_documents import entry
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_imports_api import run_import as import_camt
from test_imports_api import statement

from finance_overview.main import create_app
from finance_overview.money import Money
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.models import ImportBatch, Transaction, TransactionStatus
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
# The columns that a user writes by hand from the PDF statements.
HEADER = "Buchungsdatum;Wertstellungsdatum;Betrag;Buchungstext"
PROFILE = {
    "delimiter": ";",
    "encoding": "utf-8",
    "header": HEADER.split(";"),
    "date_format": "DD.MM.YYYY",
    "decimal_separator": ",",
    "columns": {
        "booking_date": "Buchungsdatum",
        "value_date": "Wertstellungsdatum",
        "purpose": ["Buchungstext"],
    },
    "amount": {"kind": "signed", "column": "Betrag"},
    "currency": {"code": "EUR"},
}
# Unquoted, as written by hand.
ROWS = [
    "01.02.2020;01.02.2020;-1.000,00;Abschlussgebühr",
    "15.02.2020;15.02.2020;100,00;Sparrate",
    "31.12.2020;31.12.2020;0,05;Zinsen",
    "31.12.2020;31.12.2020;-12,00;Kontogebühr",
    "15.01.2026;15.01.2026;2.500,00;Sonderzahlung",
]
TERMS = {
    "contract_sum": {"amount": "30000.00", "currency": "EUR"},
    "tariff": "Invented tariff",
    "contract_start": "2020-02-01",
    "interest_rate": "0.10",
    "rating_figure": "123.456",
    "rating_date": "2026-12-31",
}
EMPTY_TERMS = {
    "contract_sum_minor": None,
    "contract_sum_currency": None,
    "contract_sum_exponent": None,
    "tariff": None,
    "contract_start": None,
    "interest_rate": None,
    "rating_figure": None,
    "rating_date": None,
}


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


def new_account(
    client: TestClient, type_: str = "building_savings", name: str = "Invented"
) -> int:
    response = client.post("/api/accounts", json={"name": name, "type": type_})
    assert response.status_code == 201
    return response.json()["id"]


@pytest.fixture
def account(client: TestClient) -> int:
    return new_account(client)


def csv(*rows: str) -> bytes:
    return "\n".join([HEADER, *rows, ""]).encode()


def encoded(data: bytes) -> str:
    return base64.b64encode(data).decode()


def save_profile(client: TestClient) -> None:
    response = client.post(
        "/api/csv/profiles",
        json={
            "name": "Invented building society",
            "profile": PROFILE,
            "content": encoded(csv(*ROWS)),
        },
    )
    assert response.status_code == 201, response.json()


def run_import(client: TestClient, data: bytes, account_id: int) -> dict:
    upload = {
        "file_name": "bausparen.csv",
        "content": encoded(data),
        "account_id": account_id,
    }
    shown = client.post("/api/imports/preview", json=upload)
    assert shown.status_code == 200, shown.json()
    body = upload | {"token": shown.json()["token"], "decisions": []}
    response = client.post("/api/imports", json=body)
    assert response.status_code == 201, response.json()
    return response.json()


def listed(client: TestClient) -> list[dict]:
    response = client.get("/api/building-savings")
    assert response.status_code == 200, response.json()
    return response.json()


def only(client: TestClient) -> dict:
    (one,) = listed(client)
    return one


def save(client: TestClient, account_id: int, terms: dict):
    return client.put(f"/api/building-savings/{account_id}", json=terms)


def add_directly(
    engine: sa.Engine,
    account_id: int,
    minor: int,
    *,
    currency: str = "EUR",
    status: TransactionStatus = TransactionStatus.BOOKED,
) -> None:
    with Session(engine) as session, session.begin():
        batch = session.scalars(
            sa.select(ImportBatch).where(ImportBatch.account_id == account_id)
        ).first()
        session.add(
            Transaction(
                account_id=account_id,
                import_batch=batch,
                status=status,
                amount=Money(minor, currency),
                booking_date=None
                if status is TransactionStatus.PENDING
                else date(2026, 2, 1),
            )
        )


def test_only_building_savings_accounts_are_listed(client: TestClient) -> None:
    new_account(client, "checking", "Invented checking")
    account = new_account(client, name="Invented savings")

    assert listed(client) == [
        {
            "account_id": account,
            "name": "Invented savings",
            **EMPTY_TERMS,
            "balances": [],
            "last_booking_date": None,
        }
    ]


def test_a_hand_written_csv_without_quotes_is_imported_once(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    save_profile(client)

    result = run_import(client, csv(*ROWS), account)
    again = client.post(
        "/api/imports/preview",
        json={
            "file_name": "bausparen.csv",
            "content": encoded(csv(*ROWS)),
            "account_id": account,
        },
    ).json()

    assert result["id"] >= 1
    assert again["has_changes"] is False
    with Session(engine) as session:
        purposes = session.scalars(
            sa.select(Transaction.purpose).order_by(Transaction.id)
        ).all()
    assert purposes == [
        "Abschlussgebühr",
        "Sparrate",
        "Zinsen",
        "Kontogebühr",
        "Sonderzahlung",
    ]


def test_the_balance_is_the_sum_of_the_booked_transactions(
    client: TestClient, account: int
) -> None:
    save_profile(client)
    run_import(client, csv(*ROWS), account)

    one = only(client)

    assert one["balances"] == [
        {"currency": "EUR", "currency_exponent": 2, "balance_minor": 158805}
    ]
    assert one["last_booking_date"] == "2026-01-15"


def test_pending_entries_never_count_and_currencies_stay_apart(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    save_profile(client)
    run_import(client, csv(*ROWS[1:2]), account)
    add_directly(engine, account, 5000, status=TransactionStatus.PENDING)
    add_directly(engine, account, 700, currency="CHF")

    assert only(client)["balances"] == [
        {"currency": "CHF", "currency_exponent": 2, "balance_minor": 700},
        {"currency": "EUR", "currency_exponent": 2, "balance_minor": 10000},
    ]


def test_undoing_an_import_changes_the_balance(
    client: TestClient, account: int
) -> None:
    save_profile(client)
    run_import(client, csv(*ROWS[:2]), account)
    later = run_import(client, csv(*ROWS[1:3]), account)

    assert client.delete(f"/api/imports/{later['id']}").status_code == 204

    assert only(client)["balances"][0]["balance_minor"] == -90000


def test_terms_can_be_saved_changed_and_cleared(
    client: TestClient, account: int
) -> None:
    saved = save(client, account, TERMS)

    assert saved.status_code == 200, saved.json()
    expected = {
        "contract_sum_minor": 3_000_000,
        "contract_sum_currency": "EUR",
        "contract_sum_exponent": 2,
        "tariff": "Invented tariff",
        "contract_start": "2020-02-01",
        "interest_rate": "0.1",
        "rating_figure": "123.456",
        "rating_date": "2026-12-31",
    }
    assert saved.json() == only(client)
    assert {key: only(client)[key] for key in expected} == expected

    changed = save(client, account, TERMS | {"tariff": "  Other tariff  "})
    assert changed.json()["tariff"] == "Other tariff"

    cleared = save(client, account, {})
    assert cleared.status_code == 200
    assert {key: cleared.json()[key] for key in EMPTY_TERMS} == EMPTY_TERMS


def test_an_empty_tariff_counts_as_none(client: TestClient, account: int) -> None:
    assert save(client, account, {"tariff": "   "}).json()["tariff"] is None


def test_terms_of_an_unknown_account_are_refused(client: TestClient) -> None:
    response = save(client, 999, TERMS)

    assert response.status_code == 404
    assert response.json() == {"detail": "account_not_found"}


def test_terms_of_another_account_type_are_refused(client: TestClient) -> None:
    account = new_account(client, "settlement")

    response = save(client, account, TERMS)

    assert response.status_code == 409
    assert response.json() == {"detail": "account_type_mismatch"}


@pytest.mark.parametrize(
    "contract_sum",
    [
        {"amount": "-1.00", "currency": "EUR"},
        {"amount": "0", "currency": "EUR"},
        {"amount": "1.001", "currency": "EUR"},
        {"amount": "1,00", "currency": "EUR"},
        {"amount": "1.00", "currency": "XXX"},
    ],
)
def test_an_invalid_contract_sum_is_refused(
    client: TestClient, account: int, contract_sum: dict
) -> None:
    response = save(client, account, {"contract_sum": contract_sum})

    assert response.status_code == 422
    assert response.json() == {"detail": "invalid_contract_sum"}


@pytest.mark.parametrize(
    "terms",
    [
        {"interest_rate": "1,5"},
        {"interest_rate": "-0.5"},
        {"interest_rate": "100.01"},
        {"interest_rate": "0.12345"},
        {"interest_rate": "1e2"},
        {"interest_rate": 1.5},
        {"rating_figure": "12.5"},
        {"rating_date": "2026-12-31"},
        {"rating_figure": "-1", "rating_date": "2026-12-31"},
        {"rating_figure": "1.2.3", "rating_date": "2026-12-31"},
        {"tariff": "x" * 101},
        {"tariff": "Invented\ntariff"},
        {"contract_start": "1899-12-31"},
        {"unknown": "value"},
    ],
)
def test_invalid_terms_are_refused(
    client: TestClient, account: int, terms: dict
) -> None:
    before = save(client, account, TERMS).json()

    response = save(client, account, terms)

    assert response.status_code == 422
    assert only(client) == before


def test_other_accounts_have_no_terms(client: TestClient) -> None:
    account = new_account(client, "checking")

    assert listed(client) == []
    assert save(client, account, {}).status_code == 409


def figures(client: TestClient, **body: object) -> dict:
    response = client.post("/api/dashboard", json=body)
    assert response.status_code == 200, response.json()
    return response.json()


def transaction_id(engine: sa.Engine, account_id: int, purpose: str) -> int:
    with Session(engine) as session:
        return session.scalars(
            sa.select(Transaction.id).where(
                Transaction.account_id == account_id, Transaction.purpose == purpose
            )
        ).one()


def test_interest_is_income_fees_are_expense_and_deposits_are_transfers(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    save_profile(client)
    run_import(
        client,
        csv(
            "15.03.2026;15.03.2026;100,00;Sparrate",
            "31.03.2026;31.03.2026;0,05;Zinsen",
            "31.03.2026;31.03.2026;-12,00;Kontogebühr",
        ),
        account,
    )
    checking = new_account(client, "checking", "Invented checking")
    run_import(client, csv("15.03.2026;15.03.2026;-100,00;Bausparen"), checking)
    linked = client.post(
        "/api/transfers",
        json={
            "transaction_ids": [
                transaction_id(engine, checking, "Bausparen"),
                transaction_id(engine, account, "Sparrate"),
            ]
        },
    )
    assert linked.status_code == 201, linked.json()

    (currency,) = figures(client, months=1)["currencies"]

    month = currency["months"][-1]
    assert (month["income_minor"], month["expense_minor"]) == (5, -1200)


def test_the_net_worth_shows_the_computed_balance_over_time(
    client: TestClient, account: int
) -> None:
    save_profile(client)
    run_import(
        client,
        csv(
            "15.12.2025;15.12.2025;1.000,00;Sparrate",
            "15.01.2026;15.01.2026;100,00;Sparrate",
            "31.01.2026;31.01.2026;-12,00;Kontogebühr",
            "31.01.2026;31.01.2026;0,05;Zinsen",
        ),
        account,
    )

    found = client.get("/api/net-worth").json()

    (value,) = found["accounts"]
    assert (value["account_id"], value["basis"], value["value_minor"]) == (
        account,
        "computed",
        108805,
    )
    (euro,) = found["totals"]
    assert euro["points"] == [
        {"date": "2025-12-15", "total_minor": 100000},
        {"date": "2026-01-15", "total_minor": 110000},
        {"date": "2026-01-31", "total_minor": 108805},
    ]


def test_regular_payments_from_the_checking_account_are_suggested_as_transfers(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    save_profile(client)
    run_import(
        client,
        csv(
            "05.01.2026;05.01.2026;75,00;Sparrate",
            "22.01.2026;22.01.2026;75,00;Sparrate",
        ),
        account,
    )
    giro = new_account(client, "checking", "Invented checking")
    payments = [
        entry("75.00", day=day, counterparty_iban="DE00000000000000000009")
        for day in (2, 20)
    ]
    import_camt(client, statement(*payments, iban="DE00000000000000000001"), giro)

    suggestions = client.post("/api/transfers/detect").json()["suggestions"]

    assert [
        (s["outgoing"]["account_id"], s["incoming"]["account_id"], s["certainty"])
        for s in suggestions
    ] == [(giro, account, "unconfirmed")] * 2
    # Nothing is linked until the user confirms it.
    assert client.get("/api/transfers").json()["total"] == 0
