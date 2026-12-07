"""Recurring payments: suggestions, decisions, and what imports change."""

from datetime import UTC, date, datetime, timedelta

import pytest
import sqlalchemy as sa
from camt_documents import entry
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_imports_api import new_account, preview, run_import, statement, undo

from finance_overview import recurring
from finance_overview.main import create_app
from finance_overview.money import Money
from finance_overview.recurrence import add_months
from finance_overview.statements import TransactionStatus
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.models import (
    Account,
    AccountType,
    ImportBatch,
    RecurringMember,
    RecurringSeries,
    Transaction,
    Transfer,
    TransferMember,
)

BASE = "http://127.0.0.1:8000"
TODAY = date(2026, 7, 5)
CREDITOR = "DE00ZZZ00000000001"


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    schema.upgrade_schema(engine)
    return engine


@pytest.fixture
def client(engine: sa.Engine) -> TestClient:
    app = create_app(database=engine)
    app.dependency_overrides[recurring.today] = lambda: TODAY
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


class Ledger:
    """Writes invented transactions straight into the database."""

    def __init__(self, engine: sa.Engine) -> None:
        self.engine = engine
        with Session(engine) as session, session.begin():
            account = Account(name="Invented account", type=AccountType.CHECKING)
            batch = ImportBatch(
                account=account,
                source_name="invented",
                source_format="invented",
                imported_at=datetime(2026, 5, 1, tzinfo=UTC),
            )
            session.add(batch)
            session.flush()
            self.account_id, self.batch_id = account.id, batch.id

    def add(
        self,
        day: date,
        minor: int = -999,
        name: str | None = "Invented Streaming",
        *,
        currency: str = "EUR",
        status: TransactionStatus = TransactionStatus.BOOKED,
        mandate: str | None = None,
        creditor: str | None = None,
        purpose: str | None = None,
    ) -> int:
        with Session(self.engine) as session, session.begin():
            transaction = Transaction(
                account_id=self.account_id,
                import_batch_id=self.batch_id,
                status=status,
                amount=Money(minor, currency),
                booking_date=day,
                counterparty_name=name,
                mandate_reference=mandate,
                creditor_id=creditor,
                purpose=purpose,
            )
            session.add(transaction)
            session.flush()
            return transaction.id

    def monthly(
        self, months: int, minor: int = -999, start: int = 1, **kw
    ) -> list[int]:
        first = date(2026, start, 3)
        return [self.add(add_months(first, i), minor, **kw) for i in range(months)]


@pytest.fixture
def ledger(engine: sa.Engine) -> Ledger:
    return Ledger(engine)


def detect(client: TestClient) -> dict:
    response = client.post("/api/recurring/detect")
    assert response.status_code == 200, response.json()
    return response.json()


def confirm(client: TestClient, ids: list[int]):
    return client.post("/api/recurring/series", json={"transaction_ids": ids})


def reject(client: TestClient, ids: list[int]):
    return client.post("/api/recurring/rejections", json={"transaction_ids": ids})


def listed_ids(item: dict) -> list[int]:
    return [t["id"] for t in item["transactions"]]


def test_nothing_is_suggested_without_payments(client: TestClient) -> None:
    assert detect(client) == {
        "series": [],
        "suggestions": [],
        "rejected": [],
        "totals": [],
    }


def test_a_suggestion_names_the_transactions_that_led_to_it(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(4)

    [suggestion] = detect(client)["suggestions"]

    assert suggestion["id"] == 0
    assert suggestion["interval"] == "monthly"
    assert suggestion["basis"] == "counterparty"
    assert suggestion["name"] == "Invented Streaming"
    assert suggestion["payment_count"] == 4
    assert sorted(listed_ids(suggestion)) == sorted(ids)
    assert listed_ids(suggestion) == sorted(ids, reverse=True)
    assert suggestion["monthly_minor"] == -999
    assert suggestion["yearly_minor"] == -11988
    assert suggestion["currency_exponent"] == 2


def test_a_mandate_is_the_basis_when_creditor_and_mandate_are_known(
    client: TestClient, ledger: Ledger
) -> None:
    ledger.monthly(3, name="Name A", creditor=CREDITOR, mandate="M-1")
    ledger.monthly(3, start=4, name="Name B", creditor=CREDITOR, mandate="M-1")

    suggestions = detect(client)["suggestions"]

    # One mandate is one contract, whatever name the bank prints.
    assert len(suggestions) == 1
    assert suggestions[0]["basis"] == "mandate"
    assert suggestions[0]["payment_count"] == 6


PAYMENT_SERVICE = "LU00ZZZ0000000000000000001"


def purchase(merchant: str) -> str:
    """An invented purpose as a payment service prints it."""
    return (
        f"1234567890/PP.1234.PP/. {merchant}, Ihr Einkauf bei {merchant} "
        f"EREF: 111 MREF: 222 CRED: {PAYMENT_SERVICE}"
    )


def test_purchases_through_a_payment_service_are_no_subscription(
    client: TestClient, ledger: Ledger
) -> None:
    # One mandate and one name for every purchase; amounts that happen to be
    # close and months apart.
    service = {"name": "Invented Pay", "creditor": PAYMENT_SERVICE, "mandate": "M-1"}
    for month, (merchant, minor) in enumerate(
        [
            ("Invented Apps Ltd", -1099),
            ("Invented Video GmbH", -1399),
            ("Invented Phones BV", -63790),
            ("Invented Books AG", -1199),
            ("Invented Games Ltd", -1299),
            ("Invented Shoes SE", -1499),
        ],
        start=1,
    ):
        ledger.add(date(2026, month, 3), minor, purpose=purchase(merchant), **service)

    assert detect(client)["suggestions"] == []


def test_a_subscription_through_a_payment_service_is_named_by_its_merchant(
    client: TestClient, ledger: Ledger
) -> None:
    service = {"name": "Invented Pay", "creditor": PAYMENT_SERVICE, "mandate": "M-1"}
    ids = ledger.monthly(4, purpose=purchase("Invented Video GmbH"), **service)
    ledger.add(
        date(2026, 2, 17), -4999, purpose=purchase("Invented Shoes SE"), **service
    )

    [suggestion] = detect(client)["suggestions"]

    assert suggestion["basis"] == "merchant"
    assert suggestion["name"] == "Invented Video GmbH"
    assert sorted(listed_ids(suggestion)) == sorted(ids)


def test_a_confirmed_series_through_a_payment_service_takes_in_its_merchant_only(
    client: TestClient, ledger: Ledger
) -> None:
    service = {"name": "Invented Pay", "creditor": PAYMENT_SERVICE, "mandate": "M-1"}
    ids = ledger.monthly(3, purpose=purchase("Invented Video GmbH"), **service)
    assert confirm(client, ids).status_code == 201
    ledger.add(date(2026, 4, 3), -999, purpose=purchase("Invented Apps Ltd"), **service)
    later = ledger.add(
        date(2026, 4, 4), -999, purpose=purchase("Invented Video GmbH"), **service
    )

    [series] = detect(client)["series"]

    assert sorted(listed_ids(series)) == sorted([*ids, later])


def test_pending_income_and_transfers_never_count(
    client: TestClient, ledger: Ledger, engine: sa.Engine
) -> None:
    for month in (1, 2, 3):
        ledger.add(date(2026, month, 3), status=TransactionStatus.PENDING)
        ledger.add(date(2026, month, 4), 999, name="Invented Employer")
    transfers = ledger.monthly(3, name="Invented Owner")
    with Session(engine) as session, session.begin():
        link = Transfer(source="manual", size=1)
        session.add(link)
        session.flush()
        session.add_all(
            TransferMember(transaction_id=id_, transfer_id=link.id) for id_ in transfers
        )

    assert detect(client)["suggestions"] == []


def test_frequent_irregular_purchases_are_not_suggested(
    client: TestClient, ledger: Ledger
) -> None:
    day = date(2026, 1, 1)
    for step, minor in zip(
        (2, 3, 1, 5, 2, 7, 1, 3, 2, 6, 1, 4),
        (-1850, -4210, -990, -2575, -3120, -1420) * 2,
        strict=True,
    ):
        day += timedelta(days=step)
        ledger.add(day, minor, name="Invented Market")

    assert detect(client)["suggestions"] == []


def test_confirming_creates_a_series_with_its_figures(
    client: TestClient, ledger: Ledger
) -> None:
    ids = ledger.monthly(3, -999) + ledger.monthly(3, -1199, start=4)

    response = confirm(client, ids)

    assert response.status_code == 201, response.json()
    series = response.json()
    assert series["status"] == "confirmed"
    assert series["amount_minor"] == -1199
    assert series["monthly_minor"] == -1199
    assert series["yearly_minor"] == -14388
    assert series["next_expected"] == "2026-07-03"
    assert series["missed"] == 0
    assert series["price_changes"] == [
        {"day": "2026-04-03", "from_minor": -999, "to_minor": -1199}
    ]
    assert series["reasons"] == ["price_increase"]
    overview = detect(client)
    assert overview["suggestions"] == []
    assert [s["id"] for s in overview["series"]] == [series["id"]]
    assert overview["totals"] == [
        {
            "currency": "EUR",
            "currency_exponent": 2,
            "monthly_minor": -1199,
            "yearly_minor": -14388,
            "count": 1,
        }
    ]


def test_missed_payments_show_after_the_tolerance(
    client: TestClient, ledger: Ledger
) -> None:
    confirm(client, ledger.monthly(4, start=1))  # last payment 2026-04-03

    [series] = detect(client)["series"]

    # Expected 05-03, 06-03, 07-03; the last one is not late yet on 07-05.
    assert series["missed"] == 2
    assert series["reasons"] == ["missed"]


def test_a_later_payment_joins_a_confirmed_series(
    client: TestClient, ledger: Ledger
) -> None:
    confirm(client, ledger.monthly(3))
    new = ledger.add(date(2026, 4, 6), -1099)

    [series] = detect(client)["series"]

    assert new in listed_ids(series)
    assert series["amount_minor"] == -1099
    assert detect(client)["suggestions"] == []


def test_a_payment_that_does_not_continue_the_series_does_not_join(
    client: TestClient, ledger: Ledger
) -> None:
    confirm(client, ledger.monthly(3))
    ledger.add(date(2026, 4, 20), -999)

    [series] = detect(client)["series"]

    assert series["payment_count"] == 3


def test_older_history_imported_later_joins_too(
    client: TestClient, ledger: Ledger
) -> None:
    confirm(client, ledger.monthly(3, start=3))
    older = [ledger.add(date(2026, 2, 3)), ledger.add(date(2026, 1, 3))]

    [series] = detect(client)["series"]

    assert set(older) <= set(listed_ids(series))


def test_rejected_suggestions_do_not_return_and_absorb_later_payments(
    client: TestClient, ledger: Ledger
) -> None:
    assert reject(client, ledger.monthly(3)).status_code == 204
    for month in range(4, 8):
        ledger.add(date(2026, month, 3))

    overview = detect(client)

    assert overview["suggestions"] == []
    assert overview["series"] == []
    [rejected] = overview["rejected"]
    assert rejected["payment_count"] == 7
    assert rejected["status"] == "rejected"


def test_forgetting_a_rejection_suggests_the_payments_again(
    client: TestClient, ledger: Ledger
) -> None:
    reject(client, ledger.monthly(3))
    [rejected] = detect(client)["rejected"]

    assert client.delete(f"/api/recurring/series/{rejected['id']}").status_code == 204

    overview = detect(client)
    assert overview["rejected"] == []
    assert len(overview["suggestions"]) == 1


def test_forgetting_a_confirmation_frees_the_payments(
    client: TestClient, ledger: Ledger
) -> None:
    series = confirm(client, ledger.monthly(3)).json()

    client.delete(f"/api/recurring/series/{series['id']}")

    overview = detect(client)
    assert overview["series"] == []
    assert len(overview["suggestions"]) == 1


def test_a_new_series_of_the_same_payee_after_a_rejection_is_still_suggested(
    client: TestClient, ledger: Ledger
) -> None:
    reject(client, ledger.monthly(3, name="Invented Gym"))
    # Another contract with another price and rhythm is not the rejected one.
    day = date(2026, 1, 5)
    for _ in range(4):
        ledger.add(day, -2500, name="Invented Gym")
        day += timedelta(days=7)

    [suggestion] = detect(client)["suggestions"]

    assert suggestion["interval"] == "weekly"


def test_several_contracts_with_one_provider(
    client: TestClient, ledger: Ledger
) -> None:
    first = ledger.monthly(6, -999, name="Invented Provider")
    second = [
        ledger.add(add_months(date(2026, 1, 15), i), -399, name="Invented Provider")
        for i in range(6)
    ]

    suggestions = detect(client)["suggestions"]

    assert sorted(sorted(listed_ids(s)) for s in suggestions) == sorted([first, second])
    confirm(client, first)
    confirm(client, second)
    series = detect(client)["series"]
    assert [s["reasons"] for s in series] == [["several_contracts"]] * 2
    assert detect(client)["totals"][0]["monthly_minor"] == -1398


def test_currencies_are_kept_apart_in_the_totals(
    client: TestClient, ledger: Ledger
) -> None:
    confirm(client, ledger.monthly(3, -1000, name="Invented Euro Shop"))
    confirm(
        client, ledger.monthly(3, -2000, name="Invented Dollar Shop", currency="USD")
    )

    totals = detect(client)["totals"]

    assert [(t["currency"], t["monthly_minor"]) for t in totals] == [
        ("EUR", -1000),
        ("USD", -2000),
    ]


def test_ending_and_resuming_a_series(client: TestClient, ledger: Ledger) -> None:
    series = confirm(client, ledger.monthly(4)).json()
    url = f"/api/recurring/series/{series['id']}"

    ended = client.patch(url, json={"ended": True}).json()

    assert ended["ended"] is True
    assert ended["next_expected"] is None
    assert ended["missed"] == 0
    assert detect(client)["totals"] == []
    assert client.patch(url, json={"ended": False}).json()["ended"] is False
    assert len(detect(client)["totals"]) == 1


def test_merging_two_series(client: TestClient, ledger: Ledger) -> None:
    first = confirm(client, ledger.monthly(3, name="Invented Old Name")).json()
    second = confirm(
        client, ledger.monthly(3, -1500, start=4, name="Invented New Name")
    ).json()

    response = client.post(
        f"/api/recurring/series/{first['id']}/merge", json={"series_id": second["id"]}
    )

    assert response.status_code == 200, response.json()
    merged = response.json()
    assert merged["payment_count"] == 6
    assert merged["name"] == "Invented New Name"
    assert [s["id"] for s in detect(client)["series"]] == [first["id"]]


def test_merging_needs_confirmed_series_of_one_currency(
    client: TestClient, ledger: Ledger
) -> None:
    euro = confirm(client, ledger.monthly(3)).json()
    dollar = confirm(client, ledger.monthly(3, name="Other", currency="USD")).json()
    reject(client, ledger.monthly(3, name="Rejected One"))
    rejected = detect(client)["rejected"][0]
    url = f"/api/recurring/series/{euro['id']}/merge"

    assert client.post(url, json={"series_id": dollar["id"]}).status_code == 422
    assert client.post(url, json={"series_id": euro["id"]}).status_code == 422
    assert client.post(url, json={"series_id": rejected["id"]}).status_code == 409
    assert client.post(url, json={"series_id": 9999}).status_code == 404


def test_a_rejected_series_cannot_be_ended(client: TestClient, ledger: Ledger) -> None:
    reject(client, ledger.monthly(3))
    [rejected] = detect(client)["rejected"]

    response = client.patch(
        f"/api/recurring/series/{rejected['id']}", json={"ended": True}
    )

    assert response.status_code == 409


def test_invalid_decisions(
    client: TestClient, ledger: Ledger, engine: sa.Engine
) -> None:
    ids = ledger.monthly(3)
    other = ledger.add(date(2026, 1, 20), 5000, name="Invented Employer")
    pending = ledger.add(date(2026, 4, 3), status=TransactionStatus.PENDING)
    dollars = ledger.add(date(2026, 4, 3), currency="USD")
    scattered = [ledger.add(date(2026, 1, 1)), ledger.add(date(2026, 1, 12))]

    assert confirm(client, ids[:1]).status_code == 422
    assert confirm(client, [ids[0], ids[0]]).status_code == 422
    assert confirm(client, [ids[0], 99999]).status_code == 404
    assert confirm(client, [*ids[:2], other]).status_code == 422
    assert confirm(client, [*ids[:2], pending]).status_code == 422
    assert confirm(client, [*ids[:2], dollars]).status_code == 422
    assert confirm(client, scattered).status_code == 422
    assert (
        client.post("/api/recurring/series", json={"transaction_ids": "x"}).status_code
        == 422
    )
    assert confirm(client, ids).status_code == 201
    assert confirm(client, ids[:2]).status_code == 409
    assert reject(client, ids).status_code == 409
    assert client.delete("/api/recurring/series/9999").status_code == 404


def test_a_transfer_leaves_a_series(
    client: TestClient, ledger: Ledger, engine: sa.Engine
) -> None:
    ids = ledger.monthly(4)
    confirm(client, ids)
    with Session(engine) as session, session.begin():
        link = Transfer(source="manual", size=1)
        session.add(link)
        session.flush()
        session.add(TransferMember(transaction_id=ids[-1], transfer_id=link.id))

    [series] = detect(client)["series"]

    assert ids[-1] not in listed_ids(series)
    assert series["payment_count"] == 3


# Through the import pipeline: weekly payments in a camt.052 file.
def weekly(*days: int, amount: str = "9.99") -> list[str]:
    return [
        entry(amount, "DBIT", day=day, name="Invented Newsletter", purpose="Abo")
        for day in days
    ]


def test_a_series_is_suggested_from_an_import_and_ends_with_its_undo(
    client: TestClient, engine: sa.Engine
) -> None:
    account = new_account(client)
    imported = run_import(client, statement(*weekly(5, 12, 19, 26)), account)

    [suggestion] = detect(client)["suggestions"]
    assert suggestion["interval"] == "weekly"
    assert suggestion["payment_count"] == 4
    assert confirm(client, listed_ids(suggestion)).status_code == 201

    assert undo(client, imported["id"]).status_code == 409  # a manual decision
    assert undo(client, imported["id"], discard_manual_changes=True).status_code == 204

    overview = detect(client)
    assert overview["series"] == []
    with Session(engine) as session:
        assert session.scalar(sa.select(sa.func.count(RecurringSeries.id))) == 0
        assert session.scalar(sa.select(sa.func.count(RecurringMember.series_id))) == 0


def test_importing_the_same_file_twice_keeps_the_decision(
    client: TestClient,
) -> None:
    account = new_account(client)
    data = statement(*weekly(5, 12, 19, 26))
    run_import(client, data, account)
    [suggestion] = detect(client)["suggestions"]
    confirm(client, listed_ids(suggestion))

    again = preview(client, data, account)
    assert again["has_changes"] is False

    overview = detect(client)
    assert overview["suggestions"] == []
    assert [s["payment_count"] for s in overview["series"]] == [4]


def test_a_later_import_extends_a_decided_series(client: TestClient) -> None:
    account = new_account(client)
    run_import(client, statement(*weekly(5, 12, 19)), account)
    found = client.post(
        "/api/transactions/search", json={"account_ids": [account]}
    ).json()
    series = confirm(client, [t["id"] for t in found["items"]]).json()

    run_import(client, statement(*weekly(5, 12, 19, 26)), account)

    # Without a call of the page: the confirmed import itself took the payment in.
    with Session(client.app.state.database) as session:
        assert session.scalar(sa.select(sa.func.count(RecurringMember.series_id))) == 4
    [shown] = detect(client)["series"]
    assert shown["id"] == series["id"]
    assert shown["payment_count"] == 4
