"""The total of all accounts: the latest value of each and its history."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
import sqlalchemy as sa
from camt_documents import document, entry, report
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_imports_api import new_account, run_import, undo

from finance_overview.main import create_app
from finance_overview.money import Money
from finance_overview.statements import SecurityKind
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.models import (
    Account,
    AccountType,
    ImportBatch,
    SecurityPrice,
    Transaction,
    TransactionStatus,
)

BASE = "http://127.0.0.1:8000"
IMPORTED_AT = datetime(2026, 5, 1, tzinfo=UTC)
ISIN = "XX0000000001"
OTHER_ISIN = "XX0000000002"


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
    """Writes invented data of one account straight into the database."""

    def __init__(self, engine: sa.Engine, account_type: AccountType) -> None:
        self.engine = engine
        with Session(engine) as session, session.begin():
            account = Account(name="Invented", type=account_type)
            session.add(account)
            session.flush()
            self.account_id = account.id
        self.batch_id = self.stated(None, None)

    def stated(self, day: date | None, minor: int | None, currency: str = "EUR") -> int:
        """A new import, with the closing balance its file stated."""
        with Session(self.engine) as session, session.begin():
            batch = ImportBatch(
                account_id=self.account_id,
                source_name="invented",
                source_format="invented",
                imported_at=IMPORTED_AT,
                closing_balance_minor=minor,
                closing_balance_currency=currency if minor is not None else None,
                closing_balance_date=day,
            )
            session.add(batch)
            session.flush()
            return batch.id

    def add(
        self,
        day: date,
        minor: int,
        *,
        currency: str = "EUR",
        status: TransactionStatus = TransactionStatus.BOOKED,
        kind: SecurityKind | None = None,
        quantity: str | None = None,
        symbol: str = ISIN,
    ) -> None:
        with Session(self.engine) as session, session.begin():
            batch_id = session.scalar(
                sa.select(sa.func.max(ImportBatch.id)).where(
                    ImportBatch.account_id == self.account_id
                )
            )
            session.add(
                Transaction(
                    account_id=self.account_id,
                    import_batch_id=batch_id,
                    status=status,
                    amount=Money(minor, currency),
                    booking_date=day,
                    kind=kind,
                    symbol=symbol if kind else None,
                    quantity=Decimal(quantity) if quantity else None,
                )
            )


def keep_price(
    engine: sa.Engine,
    day: date,
    price: str,
    *,
    symbol: str = ISIN,
    currency: str = "EUR",
) -> None:
    with Session(engine) as session, session.begin():
        session.add(
            SecurityPrice(
                symbol=symbol,
                currency=currency,
                day=day,
                price=Decimal(price),
                exchange="XETRA",
                fetched_at=IMPORTED_AT,
            )
        )


def net_worth(client: TestClient) -> dict:
    response = client.get("/api/net-worth")
    assert response.status_code == 200, response.json()
    return response.json()


def holdings_worth(client: TestClient) -> list[dict]:
    """The values of the securities, without the cash beside them."""
    return [a for a in net_worth(client)["accounts"] if a["basis"] != "computed"]


def points(client: TestClient) -> list[tuple[str, int]]:
    (total,) = net_worth(client)["totals"]
    return [(p["date"], p["total_minor"]) for p in total["points"]]


def test_no_accounts_give_nothing(client: TestClient) -> None:
    assert net_worth(client) == {
        "totals": [],
        "accounts": [],
        "missing_account_ids": [],
    }


def test_the_newest_stated_balance_is_the_value_of_an_account(
    client: TestClient, engine: sa.Engine
) -> None:
    giro = Ledger(engine, AccountType.CHECKING)
    giro.stated(date(2026, 3, 31), 50_00)
    giro.stated(date(2026, 1, 31), 10_00)

    result = net_worth(client)

    assert result["accounts"] == [
        {
            "account_id": giro.account_id,
            "currency": "EUR",
            "currency_exponent": 2,
            "value_minor": 50_00,
            "as_of": "2026-03-31",
            "basis": "stated",
            "incomplete": False,
        }
    ]


def test_the_newest_import_wins_for_the_same_day(
    client: TestClient, engine: sa.Engine
) -> None:
    giro = Ledger(engine, AccountType.CHECKING)
    giro.stated(date(2026, 3, 31), 50_00)
    giro.stated(date(2026, 3, 31), 70_00)

    (value,) = net_worth(client)["accounts"]

    assert value["value_minor"] == 70_00


def test_building_savings_add_up_their_booked_transactions(
    client: TestClient, engine: sa.Engine
) -> None:
    savings = Ledger(engine, AccountType.BUILDING_SAVINGS)
    # A stated balance would count the same money twice.
    savings.stated(date(2026, 2, 28), 99_00)
    savings.add(date(2026, 1, 15), 100_00)
    savings.add(date(2026, 2, 15), 50_00)
    savings.add(date(2026, 2, 20), 1_00, status=TransactionStatus.PENDING)

    (value,) = net_worth(client)["accounts"]

    assert (value["basis"], value["value_minor"], value["as_of"]) == (
        "computed",
        150_00,
        "2026-02-15",
    )


def test_securities_count_with_their_invested_money(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 10), -300_00, kind=SecurityKind.BUY, quantity="3")
    depot.add(date(2026, 2, 10), 150_00, kind=SecurityKind.SELL, quantity="-1")
    # A dividend is income, not part of what the holding cost.
    depot.add(date(2026, 2, 12), 5_00, kind=SecurityKind.DIVIDEND)

    (value,) = holdings_worth(client)

    assert (value["basis"], value["value_minor"], value["as_of"]) == (
        "cost",
        200_00,
        "2026-02-10",
    )
    assert value["incomplete"] is False


def test_selling_more_than_was_bought_marks_the_cost_incomplete(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 10), 100_00, kind=SecurityKind.SELL, quantity="-1")

    (value,) = holdings_worth(client)

    assert value["incomplete"] is True


def test_a_price_replaces_the_cost_from_its_day_on(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 10), 395_00, kind=SecurityKind.DEPOSIT)
    depot.add(date(2026, 1, 10), -300_00, kind=SecurityKind.BUY, quantity="3")
    keep_price(engine, date(2026, 3, 2), "110.005")
    keep_price(engine, date(2026, 3, 3), "90")
    depot.add(date(2026, 3, 5), -95_00, kind=SecurityKind.BUY, quantity="1")

    assert holdings_worth(client) == [
        {
            "account_id": depot.account_id,
            "currency": "EUR",
            "currency_exponent": 2,
            "value_minor": 360_00,
            # The later purchase is valued at the price of this day.
            "as_of": "2026-03-03",
            "basis": "market",
            "incomplete": False,
        }
    ]
    # 95.00 stay as cash until the second purchase.
    assert points(client) == [
        ("2026-01-10", 300_00 + 95_00),
        # 330.015, rounded once.
        ("2026-03-02", 330_02 + 95_00),
        ("2026-03-03", 270_00 + 95_00),
        ("2026-03-05", 360_00),
    ]


def test_holdings_without_a_price_keep_their_cost_in_a_row_of_their_own(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 10), 350_00, kind=SecurityKind.DEPOSIT)
    depot.add(date(2026, 1, 10), -300_00, kind=SecurityKind.BUY, quantity="3")
    depot.add(
        date(2026, 1, 12),
        -50_00,
        kind=SecurityKind.BUY,
        quantity="1",
        symbol=OTHER_ISIN,
    )
    keep_price(engine, date(2026, 3, 2), "110")
    # A price in another currency says nothing about this holding.
    keep_price(engine, date(2026, 3, 2), "70", symbol=OTHER_ISIN, currency="USD")

    assert [
        (a["basis"], a["value_minor"], a["as_of"]) for a in holdings_worth(client)
    ] == [
        ("market", 330_00, "2026-03-02"),
        ("cost", 50_00, "2026-01-12"),
    ]
    assert [t["total_minor"] for t in net_worth(client)["totals"]] == [380_00]


def test_the_market_value_is_as_old_as_its_oldest_price(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    for symbol in (ISIN, OTHER_ISIN):
        depot.add(
            date(2026, 1, 10),
            -100_00,
            kind=SecurityKind.BUY,
            quantity="1",
            symbol=symbol,
        )
    keep_price(engine, date(2026, 3, 2), "110")
    keep_price(engine, date(2026, 3, 9), "120", symbol=OTHER_ISIN)

    (value,) = holdings_worth(client)

    assert (value["value_minor"], value["as_of"]) == (230_00, "2026-03-02")


def test_a_price_from_before_the_purchase_values_it_from_the_start(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 10), 100_00, kind=SecurityKind.DEPOSIT)
    keep_price(engine, date(2026, 1, 9), "90")
    depot.add(date(2026, 1, 10), -100_00, kind=SecurityKind.BUY, quantity="1")

    assert points(client) == [("2026-01-10", 90_00)]


def test_a_sold_holding_leaves_no_row_beside_the_market_value(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 10), 150_00, kind=SecurityKind.DEPOSIT)
    depot.add(date(2026, 1, 10), -100_00, kind=SecurityKind.BUY, quantity="1")
    depot.add(
        date(2026, 1, 11),
        -50_00,
        kind=SecurityKind.BUY,
        quantity="1",
        symbol=OTHER_ISIN,
    )
    depot.add(
        date(2026, 2, 1),
        60_00,
        kind=SecurityKind.SELL,
        quantity="-1",
        symbol=OTHER_ISIN,
    )
    keep_price(engine, date(2026, 3, 2), "110")
    # Nothing is held any more on this day.
    keep_price(engine, date(2026, 3, 3), "70", symbol=OTHER_ISIN)

    assert [(a["basis"], a["value_minor"]) for a in holdings_worth(client)] == [
        ("market", 110_00)
    ]
    assert points(client) == [
        ("2026-01-10", 100_00 + 50_00),
        ("2026-01-11", 150_00),
        ("2026-02-01", 100_00 + 60_00),
        ("2026-03-02", 110_00 + 60_00),
    ]


def test_a_price_does_not_value_what_was_sold_but_never_bought(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 10), 100_00, kind=SecurityKind.SELL, quantity="-1")
    keep_price(engine, date(2026, 3, 2), "110")

    (value,) = holdings_worth(client)

    assert (value["basis"], value["value_minor"], value["incomplete"]) == (
        "cost",
        0,
        True,
    )


def test_the_cash_of_a_securities_account_is_the_sum_of_its_bookings(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 5), 500_00, kind=SecurityKind.DEPOSIT)
    depot.add(date(2026, 1, 10), -300_00, kind=SecurityKind.BUY, quantity="3")
    depot.add(date(2026, 1, 10), -1_00, kind=SecurityKind.FEE)
    depot.add(date(2026, 2, 12), 5_00, kind=SecurityKind.DIVIDEND)
    depot.add(date(2026, 2, 20), -50_00, kind=SecurityKind.WITHDRAWAL)
    depot.add(date(2026, 2, 21), 9_00, status=TransactionStatus.PENDING)

    result = net_worth(client)

    assert [
        (a["basis"], a["value_minor"], a["as_of"], a["incomplete"])
        for a in result["accounts"]
    ] == [
        ("cost", 300_00, "2026-01-10", False),
        ("computed", 154_00, "2026-02-20", False),
    ]
    # A purchase only moves money from the cash to the holdings.
    assert points(client) == [
        ("2026-01-05", 500_00),
        ("2026-01-10", 499_00),
        ("2026-02-12", 504_00),
        ("2026-02-20", 454_00),
    ]


def test_cash_below_zero_is_marked_incomplete(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 10), -300_00, kind=SecurityKind.BUY, quantity="3")

    cash = net_worth(client)["accounts"][-1]

    assert (cash["basis"], cash["value_minor"], cash["incomplete"]) == (
        "computed",
        -300_00,
        True,
    )


def test_a_stated_balance_of_a_securities_account_replaces_the_computed_cash(
    client: TestClient, engine: sa.Engine
) -> None:
    depot = Ledger(engine, AccountType.SECURITIES)
    depot.add(date(2026, 1, 5), 500_00, kind=SecurityKind.DEPOSIT)
    depot.add(date(2026, 1, 6), 7_00, currency="USD", kind=SecurityKind.DIVIDEND)
    depot.stated(date(2026, 1, 31), 480_00)

    assert [
        (a["currency"], a["basis"], a["value_minor"])
        for a in net_worth(client)["accounts"]
    ] == [("EUR", "stated", 480_00), ("USD", "computed", 7_00)]


def test_accounts_without_a_value_are_listed_as_missing(
    client: TestClient, engine: sa.Engine
) -> None:
    card = Ledger(engine, AccountType.CREDIT_CARD)
    card.add(date(2026, 1, 10), -20_00)

    result = net_worth(client)

    assert result["accounts"] == []
    assert result["missing_account_ids"] == [card.account_id]


def test_the_total_adds_up_each_currency_on_its_own(
    client: TestClient, engine: sa.Engine
) -> None:
    giro = Ledger(engine, AccountType.CHECKING)
    giro.stated(date(2026, 1, 31), 100_00)
    giro.stated(date(2026, 3, 31), 80_00)
    savings = Ledger(engine, AccountType.BUILDING_SAVINGS)
    savings.add(date(2026, 2, 15), 40_00)
    swiss = Ledger(engine, AccountType.CHECKING)
    swiss.stated(date(2026, 2, 28), 7_00, currency="CHF")

    totals = {t["currency"]: t for t in net_worth(client)["totals"]}

    assert sorted(totals) == ["CHF", "EUR"]
    assert totals["CHF"]["total_minor"] == 7_00
    assert totals["EUR"]["total_minor"] == 120_00
    # Each account counts from its first value, with its latest one until then.
    assert totals["EUR"]["points"] == [
        {"date": "2026-01-31", "total_minor": 100_00},
        {"date": "2026-02-15", "total_minor": 140_00},
        {"date": "2026-03-31", "total_minor": 120_00},
    ]


def test_undoing_the_import_with_the_balance_removes_it(client: TestClient) -> None:
    account = new_account(client)
    run_import(client, document(report(entry("10.00", day=2))), account)
    stated = run_import(
        client,
        document(report(entry("5.00", day=3), opening="90.00", closing="85.00")),
        account,
    )
    assert net_worth(client)["accounts"][0]["value_minor"] == 85_00

    assert undo(client, stated["id"]).status_code in (200, 204)

    assert net_worth(client)["missing_account_ids"] == [account]
