"""The figures of the dashboard: months, categories, and gaps."""

from datetime import UTC, date, datetime

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from finance_overview import accounts
from finance_overview.main import create_app
from finance_overview.money import Money
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.models import (
    Account,
    AccountType,
    AssignmentSource,
    Category,
    CategoryAssignment,
    ImportBatch,
    Transaction,
    TransactionStatus,
    Transfer,
    TransferMember,
)

BASE = "http://127.0.0.1:8000"
IMPORTED_AT = datetime(2026, 5, 1, tzinfo=UTC)


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    schema.upgrade_schema(engine)
    return engine


@pytest.fixture
def client(engine: sa.Engine) -> TestClient:
    return TestClient(
        create_app(database=engine), base_url=BASE, headers={"Origin": BASE}
    )


class Ledger:
    """Writes invented transactions of one account straight into the database."""

    def __init__(
        self,
        engine: sa.Engine,
        name: str = "Invented account",
        account_type: AccountType = AccountType.CHECKING,
    ) -> None:
        self.engine = engine
        with Session(engine) as session, session.begin():
            self.account = Account(name=name, type=account_type)
            self.batch = ImportBatch(
                account=self.account,
                source_name="invented",
                source_format="invented",
                imported_at=IMPORTED_AT,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 12, 31),
            )
            session.add(self.batch)
            session.flush()
            self.account_id = self.account.id
            self.batch_id = self.batch.id

    def add(
        self,
        day: date | None,
        minor: int,
        *,
        currency: str = "EUR",
        status: TransactionStatus = TransactionStatus.BOOKED,
        category: str | None = None,
        transfer: bool = False,
    ) -> int:
        with Session(self.engine) as session, session.begin():
            transaction = Transaction(
                account_id=self.account_id,
                import_batch_id=self.batch_id,
                status=status,
                amount=Money(minor, currency),
                booking_date=day,
            )
            session.add(transaction)
            session.flush()
            if category is not None:
                category_id = session.scalar(
                    sa.select(Category.id).where(Category.name == category)
                )
                session.add(
                    CategoryAssignment(
                        transaction_id=transaction.id,
                        category_id=category_id,
                        source=AssignmentSource.MANUAL,
                    )
                )
            if transfer:
                link = Transfer(source="manual", size=1)
                session.add(link)
                session.flush()
                session.add(
                    TransferMember(transaction_id=transaction.id, transfer_id=link.id)
                )
            return transaction.id


def figures(client: TestClient, **body: object) -> dict:
    response = client.post("/api/dashboard", json=body)
    assert response.status_code == 200, response.json()
    return response.json()


def category_names(client: TestClient) -> dict[int, str]:
    return {c["id"]: c["name"] for c in client.get("/api/categories").json()}


def test_empty_database_gives_an_empty_dashboard(client: TestClient) -> None:
    assert figures(client) == {
        "months": [],
        "currencies": [],
        "gaps": [],
    }


def test_months_end_at_the_newest_booked_transaction(
    client: TestClient, engine: sa.Engine
) -> None:
    ledger = Ledger(engine)
    ledger.add(date(2026, 3, 10), -100)
    ledger.add(date(2026, 2, 28), -100)

    result = figures(client, months=3)

    assert [m["month"] for m in result["months"]] == ["2026-01", "2026-02", "2026-03"]
    assert result["months"][0]["first_day"] == "2026-01-01"
    assert result["months"][1]["last_day"] == "2026-02-28"


def test_months_cross_the_new_year(client: TestClient, engine: sa.Engine) -> None:
    Ledger(engine).add(date(2026, 1, 3), -100)

    months = figures(client, months=3)["months"]

    assert [m["month"] for m in months] == ["2025-11", "2025-12", "2026-01"]


def test_income_and_expense_per_month_without_pending_and_transfers(
    client: TestClient, engine: sa.Engine
) -> None:
    ledger = Ledger(engine)
    ledger.add(date(2026, 1, 5), 250000)
    ledger.add(date(2026, 1, 6), -40000)
    ledger.add(date(2026, 1, 7), -1999)
    ledger.add(date(2026, 2, 1), -500)
    ledger.add(date(2026, 1, 8), -99999, transfer=True)
    ledger.add(date(2026, 1, 9), 99999, transfer=True)
    ledger.add(None, -77777, status=TransactionStatus.PENDING)
    ledger.add(date(2026, 2, 2), -66666, status=TransactionStatus.PENDING)

    (euro,) = figures(client, months=2)["currencies"]

    assert euro["currency"] == "EUR"
    assert euro["currency_exponent"] == 2
    assert euro["months"] == [
        {
            "income_minor": 250000,
            "expense_minor": -41999,
            "net_minor": 208001,
            "booked_count": 3,
        },
        {
            "income_minor": 0,
            "expense_minor": -500,
            "net_minor": -500,
            "booked_count": 1,
        },
    ]


def test_currencies_are_never_added_up(client: TestClient, engine: sa.Engine) -> None:
    ledger = Ledger(engine)
    ledger.add(date(2026, 1, 5), -1000)
    ledger.add(date(2026, 1, 6), -2000, currency="USD")

    currencies = figures(client, months=1)["currencies"]

    assert [c["currency"] for c in currencies] == ["EUR", "USD"]
    assert [c["months"][0]["expense_minor"] for c in currencies] == [-1000, -2000]


def test_a_month_without_transactions_is_zero(
    client: TestClient, engine: sa.Engine
) -> None:
    ledger = Ledger(engine)
    ledger.add(date(2026, 1, 5), -1000)
    ledger.add(date(2026, 3, 5), -1000)

    (euro,) = figures(client, months=3)["currencies"]

    assert euro["months"][1] == {
        "income_minor": 0,
        "expense_minor": 0,
        "net_minor": 0,
        "booked_count": 0,
    }


def test_categories_roll_up_subcategories_and_refunds_reduce_them(
    client: TestClient, engine: sa.Engine
) -> None:
    names = category_names(client)
    ids = {name: id_ for id_, name in names.items()}
    parent = next(c for c in client.get("/api/categories").json() if c["parent_id"])
    top = names[parent["parent_id"]]
    ledger = Ledger(engine)
    ledger.add(date(2026, 1, 5), -3000, category=top)
    ledger.add(date(2026, 1, 6), -2000, category=parent["name"])
    ledger.add(date(2026, 1, 7), 1500, category=top)  # a refund
    ledger.add(date(2026, 2, 1), -1000, category=top)

    (euro,) = figures(client, months=2)["currencies"]

    (row,) = euro["categories"]
    assert row["category_id"] == ids[top]
    assert row["amounts_minor"] == [-3500, -1000]
    assert row["total_minor"] == -4500
    assert row["booked_count"] == 4
    assert row["change_minor"] == 2500


def test_uncategorized_amounts_stay_visible(
    client: TestClient, engine: sa.Engine
) -> None:
    top = client.get("/api/categories").json()[0]["name"]
    ledger = Ledger(engine)
    ledger.add(date(2026, 1, 5), -3000, category=top)
    ledger.add(date(2026, 1, 6), -700)
    ledger.add(date(2026, 1, 7), -800, transfer=True)
    ledger.add(None, -900, status=TransactionStatus.PENDING)

    (euro,) = figures(client, months=1)["currencies"]

    rows = {r["category_id"]: r for r in euro["categories"]}
    assert rows[None]["total_minor"] == -700
    assert rows[None]["booked_count"] == 1
    assert sum(r["total_minor"] for r in rows.values()) == (
        euro["months"][0]["income_minor"] + euro["months"][0]["expense_minor"]
    )
    # The biggest expense comes first.
    assert euro["categories"][0]["total_minor"] == -3000
    assert rows[None]["change_minor"] is None


def test_accounts_can_be_selected(client: TestClient, engine: sa.Engine) -> None:
    first = Ledger(engine, "First")
    second = Ledger(engine, "Second")
    first.add(date(2026, 1, 5), -1000)
    second.add(date(2026, 1, 5), -250)

    both = figures(client, months=1)["currencies"][0]
    only = figures(client, months=1, account_ids=[second.account_id])["currencies"][0]

    assert both["months"][0]["expense_minor"] == -1250
    assert only["months"][0]["expense_minor"] == -250


@pytest.mark.parametrize(
    "body",
    [{"months": 0}, {"months": 37}, {"months": "3"}, {"account_ids": [0]}, {"x": 1}],
)
def test_invalid_requests_are_refused(client: TestClient, body: dict) -> None:
    assert client.post("/api/dashboard", json=body).status_code == 422


def test_months_are_complete_only_where_the_imports_cover_every_day(
    client: TestClient, engine: sa.Engine
) -> None:
    ledger = Ledger(engine)
    with Session(engine) as session, session.begin():
        batch = session.get(ImportBatch, ledger.batch_id)
        batch.period_start, batch.period_end = date(2026, 1, 1), date(2026, 1, 31)
        session.add(
            ImportBatch(
                account_id=ledger.account_id,
                source_name="later",
                source_format="invented",
                imported_at=IMPORTED_AT,
                period_start=date(2026, 3, 1),
                period_end=date(2026, 3, 20),
            )
        )
    ledger.add(date(2026, 1, 5), -1)
    ledger.add(date(2026, 3, 5), -1)

    result = figures(client, months=3)

    assert [m["complete"] for m in result["months"]] == [True, False, False]
    assert result["gaps"] == [
        {"account_id": ledger.account_id, "start": "2026-02-01", "end": "2026-02-28"}
    ]


@pytest.mark.parametrize(
    ("today", "current_until"),
    [
        (date(2026, 3, 25), "2026-03-15"),
        (date(2026, 3, 31), "2026-03-15"),
        # The month is over, so the missing days are a lack of data.
        (date(2026, 4, 1), None),
    ],
)
def test_running_month_tells_how_far_every_account_is_current(
    client: TestClient, engine: sa.Engine, today: date, current_until: str | None
) -> None:
    client.app.dependency_overrides[accounts.today] = lambda: today
    first = Ledger(engine, "First")
    second = Ledger(engine, "Second")
    with Session(engine) as session, session.begin():
        session.get(ImportBatch, first.batch_id).period_end = date(2026, 3, 20)
        session.get(ImportBatch, second.batch_id).period_end = date(2026, 3, 15)
    first.add(date(2026, 3, 5), -1)

    february, march = figures(client, months=2)["months"]

    assert (february["complete"], february["current_until"]) == (True, None)
    assert (march["complete"], march["current_until"]) == (False, current_until)


def test_running_month_that_an_account_misses_is_not_current(
    client: TestClient, engine: sa.Engine
) -> None:
    client.app.dependency_overrides[accounts.today] = lambda: date(2026, 3, 25)
    first = Ledger(engine, "First")
    second = Ledger(engine, "Second")
    with Session(engine) as session, session.begin():
        session.get(ImportBatch, second.batch_id).period_end = date(2026, 2, 10)
    first.add(date(2026, 3, 5), -1)

    (march,) = figures(client, months=1)["months"]

    assert (march["complete"], march["current_until"]) == (False, None)


def test_a_month_is_incomplete_if_any_selected_account_misses_it(
    client: TestClient, engine: sa.Engine
) -> None:
    first = Ledger(engine, "First")
    second = Ledger(engine, "Second")
    with Session(engine) as session, session.begin():
        session.get(ImportBatch, second.batch_id).period_end = date(2026, 1, 15)
    first.add(date(2026, 1, 5), -1)

    assert figures(client, months=1)["months"][0]["complete"] is False
    only = figures(client, months=1, account_ids=[first.account_id])
    assert only["months"][0]["complete"] is True


@pytest.fixture
def yearly(engine: sa.Engine) -> Ledger:
    """A building savings account with two yearly imports and a gap between them."""
    ledger = Ledger(engine, "Building savings", AccountType.BUILDING_SAVINGS)
    with Session(engine) as session, session.begin():
        batch = session.get(ImportBatch, ledger.batch_id)
        batch.period_start = batch.period_end = date(2025, 12, 31)
        session.add(
            ImportBatch(
                account_id=ledger.account_id,
                source_name="later",
                source_format="invented",
                imported_at=IMPORTED_AT,
                period_start=date(2026, 2, 28),
                period_end=date(2026, 2, 28),
            )
        )
    ledger.add(date(2026, 2, 28), 100)
    return ledger


@pytest.mark.parametrize("select_both", [False, True])
def test_building_savings_do_not_make_the_months_of_other_accounts_incomplete(
    client: TestClient, engine: sa.Engine, yearly: Ledger, select_both: bool
) -> None:
    checking = Ledger(engine, "Checking")
    checking.add(date(2026, 2, 5), -1)
    selected = [yearly.account_id, checking.account_id] if select_both else []

    result = figures(client, months=2, account_ids=selected)

    assert [m["complete"] for m in result["months"]] == [True, True]
    assert result["gaps"] == []
    # Only the check leaves the account out, not the sums.
    assert result["currencies"][0]["months"][1]["income_minor"] == 100


def test_building_savings_alone_are_checked(client: TestClient, yearly: Ledger) -> None:
    result = figures(client, months=2, account_ids=[yearly.account_id])

    assert [m["complete"] for m in result["months"]] == [False, False]
    assert result["gaps"] == [
        {"account_id": yearly.account_id, "start": "2026-01-01", "end": "2026-02-27"}
    ]


def test_eighth_migration_keeps_existing_transactions(
    key_store: MemoryKeyStore,
) -> None:
    engine = open_database(profiles.demo_profile(), key_store)
    schema.upgrade_schema(engine)
    schema.downgrade_schema(engine, "0007")
    with engine.begin() as connection:
        connection.execute(
            sa.text("INSERT INTO accounts (name, type) VALUES ('A', 'checking')")
        )
        connection.execute(
            sa.text(
                "INSERT INTO import_batches (account_id, source_name, source_format,"
                " imported_at) VALUES"
                " (1, 'invented', 'invented', '2026-05-01 00:00:00')"
            )
        )
        connection.execute(
            sa.text(
                "INSERT INTO transactions (account_id, import_batch_id, reversal,"
                " status, amount_minor, currency, booking_date) VALUES"
                " (1, 1, 0, 'booked', -500, 'EUR', '2026-03-01')"
            )
        )
    schema.upgrade_schema(engine)

    with Session(engine) as session:
        assert session.scalar(sa.select(sa.func.count(Transaction.id))) == 1
        stored = session.scalars(sa.select(ImportBatch)).one()
        assert stored.closing_balance_minor is None
    client = TestClient(
        create_app(database=engine), base_url=BASE, headers={"Origin": BASE}
    )
    (euro,) = figures(client, months=1)["currencies"]
    assert euro["months"][0]["expense_minor"] == -500
    schema.downgrade_schema(engine, "0007")
    schema.upgrade_schema(engine)
