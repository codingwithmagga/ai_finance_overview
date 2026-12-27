from datetime import date, timedelta
from decimal import Decimal

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from sqlalchemy.orm import Session

from finance_overview import demo, securities
from finance_overview.contract_terms import Missing, schedule
from finance_overview.contracts import terms_of
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.models import (
    Account,
    AccountType,
    BuildingSavingsTerms,
    CategoryAssignment,
    Contract,
    ImportBatch,
    Rule,
    Transaction,
    TransactionStatus,
    Transfer,
    TransferMember,
)
from finance_overview.storage.schema import upgrade_schema

TODAY = date(2026, 3, 17)


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    upgrade_schema(engine)
    return engine


def entries(accounts: list[demo.DemoAccount]) -> list[demo.DemoTransaction]:
    return [entry for account in accounts for entry in account.transactions]


def test_same_date_gives_the_same_data() -> None:
    assert demo.generate(TODAY) == demo.generate(TODAY)


def test_data_covers_every_account_type() -> None:
    accounts = demo.generate(TODAY)

    assert {account.type for account in accounts} == set(AccountType)


@pytest.mark.parametrize(
    "today",
    [date(2026, 1, 1), date(2026, 3, 17), date(2028, 2, 29), date(2026, 12, 31)],
)
def test_every_account_covers_at_least_twelve_full_months(today: date) -> None:
    for account in demo.generate(today):
        booked = [
            entry.booking_date
            for entry in account.transactions
            if entry.status is TransactionStatus.BOOKED
        ]
        months = {(day.year, day.month) for day in booked}
        current = (today.year, today.month)

        assert len(months - {current}) >= 12, account.name
        assert max(booked) <= today
        assert min(booked) >= date(today.year - 2, today.month, 1)
        # No month is left out.
        indices = sorted(year * 12 + month for year, month in months)
        assert indices == list(range(indices[0], indices[-1] + 1))


def test_data_contains_the_cases_that_later_steps_need() -> None:
    accounts = demo.generate(TODAY)
    everything = entries(accounts)
    booked = [e for e in everything if e.status is TransactionStatus.BOOKED]

    assert any(e.status is TransactionStatus.PENDING for e in everything)
    assert any(e.amount.amount_minor > 0 for e in booked)
    assert any(e.amount.amount_minor < 0 for e in booked)
    assert {e.amount.currency for e in booked} >= {"EUR", "USD"}
    # Genuinely identical transactions.
    assert any(len(set(a.transactions)) < len(a.transactions) for a in accounts)
    # Every transfer between own accounts has both sides.
    transfers = [e for e in booked if e.counterparty_name == demo.OWNER]
    assert transfers
    assert sum(e.amount.amount_minor for e in transfers) == 0


def test_counterparty_ibans_cannot_be_real() -> None:
    ibans = {e.counterparty_iban for e in entries(demo.generate(TODAY))} - {None}

    assert ibans
    # 00 is never a valid pair of check digits.
    assert all(iban.startswith("DE00") for iban in ibans)


def test_empty_database_is_filled_with_the_generated_data(engine: sa.Engine) -> None:
    demo.fill_if_empty(engine, TODAY)

    expected = demo.generate(TODAY)
    with Session(engine) as session:
        accounts = session.scalars(sa.select(Account).order_by(Account.id)).all()
        assert [(a.name, a.type) for a in accounts] == [
            (a.name, a.type) for a in expected
        ]
        transactions = session.scalars(
            sa.select(Transaction).order_by(Transaction.id)
        ).all()
        assert [t.amount for t in transactions] == [e.amount for e in entries(expected)]
        assert session.scalar(sa.select(sa.func.count(ImportBatch.id))) == len(accounts)


def test_existing_data_is_not_changed(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        session.add(Account(name="Own invented account", type=AccountType.CHECKING))

    demo.fill_if_empty(engine, TODAY)

    with Session(engine) as session:
        assert session.scalars(sa.select(Account.name)).all() == [
            "Own invented account"
        ]
        assert session.scalar(sa.select(sa.func.count(Transaction.id))) == 0


def test_demo_accounts_are_found_by_their_invented_iban(engine: sa.Engine) -> None:
    demo.fill_if_empty(engine, TODAY)

    with Session(engine) as session:
        query = (
            sa.select(Account.type, ImportBatch.account_iban)
            .join(ImportBatch)
            .order_by(Account.id)
        )
        ibans = {type_: iban for type_, iban in session.execute(query)}

    assert ibans == {
        AccountType.CHECKING: demo.GIRO_IBAN,
        AccountType.CREDIT_CARD: demo.CARD_IBAN,
        AccountType.SETTLEMENT: demo.SETTLEMENT_IBAN,
        AccountType.SECURITIES: None,
        AccountType.BUILDING_SAVINGS: demo.BUILDING_SAVINGS_IBAN,
        AccountType.SAVINGS: demo.SAVINGS_IBAN,
    }


def test_demo_data_comes_with_rules_that_categorize_some_of_it(
    engine: sa.Engine,
) -> None:
    demo.fill_if_empty(engine, TODAY)

    with Session(engine) as session:
        assigned = session.scalar(
            sa.select(sa.func.count(CategoryAssignment.transaction_id))
        )
        total = session.scalar(sa.select(sa.func.count(Transaction.id)))
        assert session.scalar(sa.select(sa.func.count(Rule.id))) == len(demo.DEMO_RULES)
        assert assigned and total and 0 < assigned < total


def test_demo_transfers_between_the_accounts_are_linked(engine: sa.Engine) -> None:
    demo.fill_if_empty(engine, TODAY)

    with Session(engine) as session:
        transfers = session.scalars(sa.select(Transfer)).all()
        linked = session.scalar(sa.select(sa.func.count(TransferMember.transaction_id)))
        assert transfers
        assert {t.size for t in transfers} == {2}
        assert linked == 2 * len(transfers)
        # The purchases and the salary are still income and expense.
        unlinked = session.scalars(
            sa.select(Transaction).where(
                ~sa.exists().where(TransferMember.transaction_id == Transaction.id)
            )
        ).all()
        assert all(t.counterparty_name != demo.OWNER for t in unlinked)


def test_demo_card_holds_a_purchase_abroad_with_its_original_amount() -> None:
    (card,) = [a for a in demo.generate(TODAY) if a.type is AccountType.CREDIT_CARD]

    abroad = [e for e in card.transactions if e.original_currency is not None]

    assert abroad
    assert all(e.original_currency == "USD" and e.purchase_date for e in abroad)
    assert all(e.amount.currency == "EUR" for e in abroad)


def test_demo_depot_holds_trades_that_make_a_holding(engine: sa.Engine) -> None:
    demo.fill_if_empty(engine, TODAY)

    with Session(engine) as session:
        (holding,) = [
            h for h in securities.holdings(session) if h.symbol == demo.FUND_ISIN
        ]
        assert Decimal(holding.quantity) > 0
        assert holding.invested_minor > 0
        assert not holding.incomplete
        assert holding.price == "112.34"
        assert holding.gain_minor is not None


def test_demo_data_comes_with_invented_contracts(engine: sa.Engine) -> None:
    demo.fill_if_empty(engine, TODAY)

    with Session(engine) as session:
        contracts = session.scalars(sa.select(Contract)).all()
        assert len(contracts) == 3
        results = [schedule(terms_of(c), TODAY) for c in contracts]
    assert [r.missing for r in results] == [(), (), (Missing.NOTICE_PERIOD,)]
    assert results[0].deadline is not None
    assert TODAY <= results[0].deadline <= TODAY + timedelta(days=30)


def test_demo_building_savings_has_terms_and_a_computed_balance_only(
    engine: sa.Engine,
) -> None:
    demo.fill_if_empty(engine, TODAY)

    with Session(engine) as session:
        account = session.scalars(
            sa.select(Account).where(Account.type == AccountType.BUILDING_SAVINGS)
        ).one()
        terms = session.get(BuildingSavingsTerms, account.id)
        assert terms is not None
        assert terms.contract_sum_minor == 3_000_000
        stated = session.scalars(
            sa.select(ImportBatch.closing_balance_minor).where(
                ImportBatch.account_id == account.id
            )
        ).all()
        assert stated == [None]
        deposits = session.scalars(
            sa.select(Transaction).where(
                Transaction.account_id == account.id,
                Transaction.purpose == "Bausparen",
            )
        ).all()
        assert deposits
        linked = session.scalars(
            sa.select(TransferMember.transaction_id).where(
                TransferMember.transaction_id.in_([d.id for d in deposits])
            )
        ).all()
        assert len(linked) == len(deposits)
