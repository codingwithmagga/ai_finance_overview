from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from conftest import MemoryKeyStore
from sqlalchemy.orm import Session

from finance_overview.money import MAX_AMOUNT_MINOR, Money
from finance_overview.statements import SecurityKind
from finance_overview.storage import errors, profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.models import (
    Account,
    AccountType,
    Base,
    BuildingSavingsTerms,
    Category,
    CategoryAssignment,
    Contract,
    ContractSeries,
    CorrespondentPair,
    DocumentLink,
    DocumentRejection,
    EmptyPeriod,
    ImportBatch,
    ProofExemption,
    RecurringMember,
    RecurringSeries,
    Rule,
    SecurityPrice,
    Transaction,
    TransactionStatus,
    Transfer,
    TransferMember,
    TransferRejection,
)

TABLES = {
    "building_savings_terms",
    "empty_periods",
    "categories",
    "category_assignments",
    "contract_series",
    "contracts",
    "correspondent_pairs",
    "document_links",
    "document_rejections",
    "proof_exemptions",
    "security_isins",
    "security_prices",
    "settings",
    "rules",
    "accounts",
    "csv_profiles",
    "import_batches",
    "transaction_sightings",
    "recurring_members",
    "recurring_series",
    "transactions",
    "transfer_members",
    "transfer_rejections",
    "transfers",
}
IMPORTED_AT = datetime(2026, 3, 4, 5, 6, 7, tzinfo=UTC)
# The columns of categories that older schema versions already have.
OLD_CATEGORY = (Category.id, Category.name, Category.parent_id)


@pytest.fixture
def empty(key_store: MemoryKeyStore) -> sa.Engine:
    return open_database(profiles.demo_profile(), key_store)


@pytest.fixture
def engine(empty: sa.Engine) -> sa.Engine:
    schema.upgrade_schema(empty)
    return empty


def table_names(engine: sa.Engine) -> set[str]:
    with engine.connect() as connection:
        return set(sa.inspect(connection).get_table_names())


def new_batch(name: str = "Invented account") -> ImportBatch:
    account = Account(name=name, type=AccountType.CHECKING)
    return ImportBatch(
        account=account,
        source_name="invented-statement",
        source_format="invented",
        imported_at=IMPORTED_AT,
    )


def new_transaction(batch: ImportBatch, **changes: object) -> Transaction:
    values: dict[str, object] = {
        "account": batch.account,
        "import_batch": batch,
        "status": TransactionStatus.BOOKED,
        "amount": Money(-1234, "EUR"),
        "booking_date": date(2026, 3, 1),
    }
    return Transaction(**(values | changes))


def test_migrations_create_the_schema_from_an_empty_database(
    empty: sa.Engine,
) -> None:
    assert table_names(empty) == set()

    schema.upgrade_schema(empty)

    assert table_names(empty) == TABLES | {"alembic_version"}


def test_migrations_match_the_models(engine: sa.Engine) -> None:
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)

        assert compare_metadata(context, Base.metadata) == []


def test_upgrading_again_keeps_the_data(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        session.add(new_transaction(new_batch()))

    schema.upgrade_schema(engine)

    with Session(engine) as session:
        assert session.scalar(sa.select(sa.func.count(Transaction.id))) == 1


def test_first_migration_can_be_reverted(engine: sa.Engine) -> None:
    schema.downgrade_schema(engine, "base")

    assert table_names(engine) == {"alembic_version"}
    schema.upgrade_schema(engine)
    assert table_names(engine) >= TABLES


def test_second_migration_keeps_existing_data(empty: sa.Engine) -> None:
    schema.upgrade_schema(empty)
    schema.downgrade_schema(empty, "0001")
    with empty.begin() as connection:
        for statement in (
            "INSERT INTO accounts VALUES (1, 'Invented', 'checking')",
            "INSERT INTO import_batches VALUES "
            "(1, 1, 'invented', 'invented', '2026-03-04 05:06:07.000000')",
            "INSERT INTO transactions (id, account_id, import_batch_id, status, "
            "amount_minor, currency, booking_date) "
            "VALUES (1, 1, 1, 'booked', -1234, 'EUR', '2026-03-01')",
        ):
            connection.exec_driver_sql(statement)

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        (transaction,) = session.scalars(sa.select(Transaction))
        assert transaction.amount == Money(-1234, "EUR")
        assert transaction.reversal is False
        assert transaction.changed_manually_at is None
        assert transaction.import_batch.account_iban is None


def test_second_migration_can_be_reverted(engine: sa.Engine) -> None:
    schema.downgrade_schema(engine, "0001")

    assert table_names(engine) == TABLES - {
        "building_savings_terms",
        "empty_periods",
        "categories",
        "category_assignments",
        "contract_series",
        "contracts",
        "csv_profiles",
        "correspondent_pairs",
        "document_links",
        "document_rejections",
        "proof_exemptions",
        "recurring_members",
        "recurring_series",
        "rules",
        "security_isins",
        "security_prices",
        "settings",
        "transaction_sightings",
        "transfer_members",
        "transfer_rejections",
        "transfers",
    } | {"alembic_version"}
    schema.upgrade_schema(engine)
    assert table_names(engine) >= TABLES


def test_third_migration_keeps_existing_imports(empty: sa.Engine) -> None:
    schema.upgrade_schema(empty)
    schema.downgrade_schema(empty, "0002")
    with empty.begin() as connection:
        for statement in (
            "INSERT INTO accounts VALUES (1, 'Invented', 'checking')",
            "INSERT INTO import_batches (id, account_id, source_name, "
            "source_format, imported_at) VALUES "
            "(1, 1, 'invented', 'invented', '2026-03-04 05:06:07.000000')",
        ):
            connection.exec_driver_sql(statement)

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        batch = session.scalars(sa.select(ImportBatch)).one()
        assert (batch.period_start, batch.period_end) == (None, None)


def test_third_migration_can_be_reverted(engine: sa.Engine) -> None:
    schema.downgrade_schema(engine, "0002")

    with engine.connect() as connection:
        columns = sa.inspect(connection).get_columns("import_batches")
    assert "period_start" not in {column["name"] for column in columns}
    schema.upgrade_schema(engine)


def test_fourth_migration_keeps_existing_data_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    schema.downgrade_schema(empty, "0003")
    assert "csv_profiles" not in table_names(empty)
    with empty.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO accounts VALUES (1, 'Invented', 'checking')"
        )

    schema.upgrade_schema(empty)

    assert "csv_profiles" in table_names(empty)
    with Session(empty) as session:
        assert session.scalars(sa.select(Account.name)).all() == ["Invented"]


def test_database_of_a_newer_version_is_left_alone(engine: sa.Engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql("UPDATE alembic_version SET version_num = '9999'")

    with pytest.raises(errors.SchemaTooNew):
        schema.upgrade_schema(engine)


def test_failed_migration_changes_nothing(empty: sa.Engine) -> None:
    # A table that is in the way makes the first migration fail halfway.
    with empty.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE transactions (x INTEGER)")

    with pytest.raises(errors.MigrationFailed):
        schema.upgrade_schema(empty)

    assert table_names(empty) == {"transactions"}


@pytest.mark.parametrize(
    "amount",
    [
        Money(0, "EUR"),
        Money(-1, "EUR"),
        Money(MAX_AMOUNT_MINOR, "EUR"),
        Money(-MAX_AMOUNT_MINOR, "EUR"),
        Money(1500, "JPY"),
        Money(-1234, "KWD"),
    ],
)
def test_amounts_round_trip_exactly(engine: sa.Engine, amount: Money) -> None:
    with Session(engine) as session, session.begin():
        session.add(new_transaction(new_batch(), amount=amount))

    with Session(engine) as session:
        assert session.scalars(sa.select(Transaction)).one().amount == amount
        stored = session.execute(
            sa.text("SELECT amount_minor, typeof(amount_minor) FROM transactions")
        ).one()
    assert tuple(stored) == (amount.amount_minor, "integer")


def test_all_transaction_fields_round_trip(engine: sa.Engine) -> None:
    details = {
        "value_date": date(2026, 3, 2),
        "counterparty_name": "Invented Bäckerei",
        "counterparty_iban": "DE00000000000000000000",
        "purpose": "Invented purpose\nsecond line",
        "end_to_end_reference": "E2E-INVENTED",
        "mandate_reference": "MANDATE-INVENTED",
        "creditor_id": "CREDITOR-INVENTED",
        "bank_reference": "BANK-INVENTED",
        "source_position": 7,
    }
    with Session(engine) as session, session.begin():
        session.add(new_transaction(new_batch(), **details))

    with Session(engine) as session:
        stored = session.scalars(sa.select(Transaction)).one()
        assert {name: getattr(stored, name) for name in details} == details
        assert stored.status is TransactionStatus.BOOKED
        assert stored.booking_date == date(2026, 3, 1)
        assert stored.import_batch.source_name == "invented-statement"
        assert stored.import_batch.source_format == "invented"
        assert stored.import_batch.imported_at == IMPORTED_AT
        assert stored.account.type is AccountType.CHECKING


def test_identical_transactions_both_survive(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        batch = new_batch()
        session.add_all([new_transaction(batch), new_transaction(batch)])

    with Session(engine) as session:
        assert session.scalar(sa.select(sa.func.count(Transaction.id))) == 2


def test_import_time_is_stored_in_utc(engine: sa.Engine) -> None:
    batch = new_batch()
    batch.imported_at = datetime(
        2026, 3, 4, 7, 6, 7, tzinfo=timezone(timedelta(hours=2))
    )
    with Session(engine) as session, session.begin():
        session.add(batch)

    with Session(engine) as session:
        assert session.scalars(sa.select(ImportBatch)).one().imported_at == IMPORTED_AT


def test_import_time_without_a_time_zone_is_rejected(engine: sa.Engine) -> None:
    batch = new_batch()
    batch.imported_at = datetime(2026, 3, 4, 5, 6, 7)

    with pytest.raises(sa.exc.StatementError), Session(engine) as session:
        session.add(batch)
        session.commit()


def test_pending_transactions_may_lack_a_booking_date(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        session.add(
            new_transaction(
                new_batch(), status=TransactionStatus.PENDING, booking_date=None
            )
        )


@pytest.mark.parametrize(
    "assignment",
    [
        "booking_date = NULL",
        "status = 'invented'",
        "amount_minor = 1.5",
        "amount_minor = 'invented'",
        f"amount_minor = {MAX_AMOUNT_MINOR + 1}",
        f"amount_minor = {-MAX_AMOUNT_MINOR - 1}",
        "amount_minor = NULL",
        "currency = 'eur'",
        "currency = 'EURO'",
        "currency = NULL",
        "account_id = 999",
        "import_batch_id = 999",
        "source_position = -1",
    ],
)
def test_database_rejects_invalid_transactions(
    engine: sa.Engine, assignment: str
) -> None:
    with Session(engine) as session, session.begin():
        session.add(new_transaction(new_batch()))

    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.exec_driver_sql(f"UPDATE transactions SET {assignment}")  # noqa: S608


@pytest.mark.parametrize("assignment", ["type = 'invented'", "name = ''"])
def test_database_rejects_invalid_accounts(engine: sa.Engine, assignment: str) -> None:
    with Session(engine) as session, session.begin():
        session.add(new_batch())

    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.exec_driver_sql(f"UPDATE accounts SET {assignment}")  # noqa: S608


def test_transaction_belongs_to_the_account_of_its_import(
    engine: sa.Engine,
) -> None:
    with Session(engine) as session, session.begin():
        first, second = new_batch("First"), new_batch("Second")
        session.add_all([first, second, new_transaction(first)])

    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE transactions SET account_id = "
            "(SELECT id FROM accounts WHERE name = 'Second')"
        )


@pytest.mark.parametrize("table", ["accounts", "import_batches"])
def test_nothing_with_transactions_can_be_deleted(
    engine: sa.Engine, table: str
) -> None:
    with Session(engine) as session, session.begin():
        session.add(new_transaction(new_batch()))

    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(sa.delete(Base.metadata.tables[table]))


def test_fifth_migration_keeps_existing_data_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    schema.downgrade_schema(empty, "0004")
    with empty.connect() as connection:
        columns = sa.inspect(connection).get_columns("transactions")
    assert "note" not in {column["name"] for column in columns}

    schema.upgrade_schema(empty)

    with empty.connect() as connection:
        columns = sa.inspect(connection).get_columns("transactions")
    assert "note" in {column["name"] for column in columns}


def test_sixth_migration_keeps_existing_transactions_and_adds_defaults(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    # Written with the current models; the downgrade keeps the rows.
    with Session(empty) as session, session.begin():
        session.add(new_transaction(new_batch()))
        session.add(new_transaction(new_batch("Other invented account")))
    schema.downgrade_schema(empty, "0005")

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        transactions = session.scalars(sa.select(Transaction)).all()
        names = {c.name: c.parent_id for c in session.scalars(sa.select(Category))}
        assert len(transactions) == 2
        assert all(t.assignment is None for t in transactions)
        assert session.scalar(sa.select(sa.func.count(Rule.id))) == 0
    assert names["Wohnen"] is None
    assert names["Miete"] is not None
    assert names["Restaurant und Café"] is not None


def test_sixth_migration_can_be_reverted(engine: sa.Engine) -> None:
    schema.downgrade_schema(engine, "0005")

    assert table_names(engine) == TABLES - {
        "building_savings_terms",
        "empty_periods",
        "categories",
        "category_assignments",
        "contract_series",
        "contracts",
        "correspondent_pairs",
        "document_links",
        "document_rejections",
        "proof_exemptions",
        "recurring_members",
        "recurring_series",
        "rules",
        "security_isins",
        "security_prices",
        "settings",
        "transfer_members",
        "transfer_rejections",
        "transfers",
    } | {"alembic_version"}
    schema.upgrade_schema(engine)


def test_assignment_needs_a_rule_exactly_for_rule_sources(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        transaction = new_transaction(new_batch())
        session.add(transaction)
    with Session(engine) as session, session.begin():
        category_id = session.scalars(sa.select(Category.id)).first()
        transaction_id = session.scalars(sa.select(Transaction.id)).one()
    invalid = (("manual", 1), ("rule", None), ("contract", 1), ("other", None))
    for source, rule_id in invalid:
        with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
            connection.execute(
                sa.insert(CategoryAssignment.__table__).values(
                    transaction_id=transaction_id,
                    category_id=category_id,
                    source=source,
                    rule_id=rule_id,
                )
            )


def test_category_cannot_be_its_own_parent(engine: sa.Engine) -> None:
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(sa.text("UPDATE categories SET parent_id = id WHERE id = 1"))


def test_seventh_migration_keeps_existing_transactions_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    # Written with the current models; the downgrade keeps the rows.
    with Session(empty) as session, session.begin():
        session.add(new_transaction(new_batch()))
        session.add(new_transaction(new_batch("Other invented account")))
    schema.downgrade_schema(empty, "0006")

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        transactions = session.scalars(sa.select(Transaction)).all()
        assert len(transactions) == 2
        assert all(t.transfer_member is None for t in transactions)
    schema.downgrade_schema(empty, "0006")
    assert table_names(empty).isdisjoint(
        {"transfers", "transfer_members", "transfer_rejections"}
    )
    schema.upgrade_schema(empty)


def test_transaction_belongs_to_at_most_one_transfer(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        batch = new_batch()
        session.add_all([new_transaction(batch), Transfer(source="auto", size=1)])
        session.add(Transfer(source="manual", size=1))
    with (
        pytest.raises(sa.exc.IntegrityError),
        Session(engine) as session,
        session.begin(),
    ):
        session.add(TransferMember(transaction_id=1, transfer_id=1))
        session.flush()
        session.add(TransferMember(transaction_id=1, transfer_id=2))


@pytest.mark.parametrize(("source", "size"), [("other", 1), ("auto", 0), ("auto", 3)])
def test_database_rejects_invalid_transfers(
    engine: sa.Engine, source: str, size: int
) -> None:
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.insert(Transfer.__table__).values(source=source, size=size)
        )


def test_rejection_is_stored_in_order_only(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        batch = new_batch()
        session.add_all([new_transaction(batch), new_transaction(batch)])
    for first, second in ((2, 1), (1, 1)):
        with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
            connection.execute(
                sa.insert(TransferRejection.__table__).values(
                    first_transaction_id=first, second_transaction_id=second
                )
            )


def test_ninth_migration_keeps_existing_transactions_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    with Session(empty) as session, session.begin():
        session.add(new_transaction(new_batch()))
    schema.downgrade_schema(empty, "0008")
    assert "purchase_date" not in columns_of(empty, "transactions")

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        (transaction,) = session.scalars(sa.select(Transaction)).all()
        assert transaction.purchase_date is None
        assert transaction.original_amount_minor is None
        assert transaction.original_currency is None
        transaction.purchase_date = date(2026, 3, 1)
        transaction.original_amount_minor = -4_000
        transaction.original_currency = "USD"
        session.commit()
    schema.downgrade_schema(empty, "0008")
    with empty.connect() as connection:
        rows = connection.execute(sa.text("SELECT COUNT(*) FROM transactions"))
        assert rows.scalar_one() == 1
    schema.upgrade_schema(empty)


def columns_of(engine: sa.Engine, table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(engine).get_columns(table)}


def test_tenth_migration_keeps_existing_transactions_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    with Session(empty) as session, session.begin():
        session.add(new_transaction(new_batch()))
        session.add(new_transaction(new_batch("Other invented account")))
    schema.downgrade_schema(empty, "0009")
    assert table_names(empty).isdisjoint({"recurring_series", "recurring_members"})

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        assert len(session.scalars(sa.select(Transaction)).all()) == 2
        assert session.scalars(sa.select(RecurringSeries)).all() == []


def test_transaction_belongs_to_at_most_one_series(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        session.add(new_transaction(new_batch()))
        session.add_all(
            [
                RecurringSeries(status="confirmed", interval="monthly", currency="EUR"),
                RecurringSeries(status="rejected", interval="weekly", currency="EUR"),
            ]
        )
    with (
        pytest.raises(sa.exc.IntegrityError),
        Session(engine) as session,
        session.begin(),
    ):
        session.add(RecurringMember(transaction_id=1, series_id=1))
        session.flush()
        session.add(RecurringMember(transaction_id=1, series_id=2))


@pytest.mark.parametrize(
    ("status", "interval"), [("other", "monthly"), ("confirmed", "daily")]
)
def test_database_rejects_invalid_series(
    engine: sa.Engine, status: str, interval: str
) -> None:
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.insert(RecurringSeries.__table__).values(
                status=status, interval=interval, currency="EUR"
            )
        )


def test_removing_a_transaction_removes_its_membership(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        session.add(new_transaction(new_batch()))
        session.add(
            RecurringSeries(status="confirmed", interval="monthly", currency="EUR")
        )
    with engine.begin() as connection:
        connection.execute(sa.text("INSERT INTO recurring_members VALUES (1, 1)"))
        connection.execute(sa.text("DELETE FROM transactions"))
        count = connection.execute(sa.text("SELECT COUNT(*) FROM recurring_members"))
        assert count.scalar_one() == 0


def test_eleventh_migration_keeps_existing_transactions_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    with Session(empty) as session, session.begin():
        session.add(new_transaction(new_batch()))
    schema.downgrade_schema(empty, "0010")
    assert columns_of(empty, "transactions").isdisjoint(
        {"kind", "isin", "security_name", "quantity", "price"}
    )

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        (transaction,) = session.scalars(sa.select(Transaction)).all()
        assert transaction.kind is None
        assert transaction.symbol is None
        assert transaction.quantity is None
        assert transaction.price is None
        transaction.kind = SecurityKind.BUY
        transaction.symbol = "ZZ00INVENT01"
        transaction.quantity = Decimal("0.000000001")
        transaction.price = Decimal("1234.5600")
        session.commit()
    with empty.connect() as connection:
        row = connection.execute(
            sa.text("SELECT kind, quantity, price FROM transactions")
        )
        # Exact decimals are stored as text, never as floats.
        assert row.one() == ("buy", "0.000000001", "1234.56")
    schema.downgrade_schema(empty, "0010")
    with empty.connect() as connection:
        rows = connection.execute(sa.text("SELECT COUNT(*) FROM transactions"))
        assert rows.scalar_one() == 1
    schema.upgrade_schema(empty)


def test_a_quantity_that_is_no_exact_decimal_is_refused(engine: sa.Engine) -> None:
    with (
        pytest.raises(sa.exc.StatementError),
        Session(engine) as session,
        session.begin(),
    ):
        transaction = new_transaction(new_batch())
        transaction.quantity = Decimal("NaN")
        session.add(transaction)


def test_twelfth_migration_renames_the_isin_column_and_keeps_its_data(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    with Session(empty) as session, session.begin():
        transaction = new_transaction(new_batch())
        transaction.kind = SecurityKind.BUY
        transaction.symbol = "ZZ00INVENT01"
        transaction.quantity = Decimal("1.5")
        session.add(transaction)
    # A database that already ran the eleventh migration names the column isin.
    schema.downgrade_schema(empty, "0011")
    assert "isin" in columns_of(empty, "transactions")
    assert "symbol" not in columns_of(empty, "transactions")
    with empty.connect() as connection:
        row = connection.execute(sa.text("SELECT isin, quantity FROM transactions"))
        assert row.one() == ("ZZ00INVENT01", "1.5")

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        (transaction,) = session.scalars(sa.select(Transaction)).all()
        assert transaction.symbol == "ZZ00INVENT01"
        assert transaction.quantity == Decimal("1.5")


def test_thirteenth_migration_keeps_existing_data_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    with Session(empty) as session, session.begin():
        session.add(new_transaction(new_batch()))
        session.add(Contract(name="Invented insurance"))
    schema.downgrade_schema(empty, "0012")
    assert table_names(empty).isdisjoint({"contracts", "contract_series", "settings"})

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        assert len(session.scalars(sa.select(Transaction)).all()) == 1
        assert session.scalars(sa.select(Contract)).all() == []


@pytest.mark.parametrize(
    "values",
    [
        {"minimum_term_count": 12},
        {"notice_unit": "months"},
        {"renewal_count": 0, "renewal_unit": "months"},
        {"notice_count": -1, "notice_unit": "days"},
        {"notice_count": 1, "notice_unit": "decades"},
        {"renewal": "sometimes"},
        {"price_minor": 999},
        {"price_minor": -1, "currency": "EUR"},
        {"payment_interval": "daily"},
        {"manual_notice_deadline": date(2026, 1, 1)},
        {
            "manual_end_date": date(2026, 1, 1),
            "manual_notice_deadline": date(2026, 1, 2),
        },
        {"status": "paused"},
        {"cancelled_on": date(2026, 1, 1)},
    ],
)
def test_database_rejects_invalid_contracts(
    engine: sa.Engine, values: dict[str, object]
) -> None:
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.insert(Contract.__table__).values(name="Invented contract", **values)
        )


def test_series_pays_for_one_contract_and_its_removal_unlinks_it(
    engine: sa.Engine,
) -> None:
    with Session(engine) as session, session.begin():
        session.add_all(
            [
                Contract(name="Invented one"),
                Contract(name="Invented two"),
                RecurringSeries(status="confirmed", interval="monthly", currency="EUR"),
            ]
        )
        session.flush()
        session.add(ContractSeries(series_id=1, contract_id=1))
    with (
        pytest.raises(sa.exc.IntegrityError),
        Session(engine) as session,
        session.begin(),
    ):
        session.add(ContractSeries(series_id=1, contract_id=2))
    with engine.begin() as connection:
        connection.execute(sa.text("DELETE FROM recurring_series"))
        count = connection.execute(sa.text("SELECT COUNT(*) FROM contract_series"))
        assert count.scalar_one() == 0


def test_fourteenth_migration_adds_categories_once_and_keeps_assignments(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    with Session(empty) as session, session.begin():
        transaction = new_transaction(new_batch())
        other = new_transaction(new_batch("Other invented account"))
        session.add_all([transaction, other])
        session.flush()
        category_id = session.scalars(sa.select(Category.id)).first()
        session.add(
            CategoryAssignment(
                transaction_id=transaction.id,
                category_id=category_id,
                source="contract",
            )
        )
        other_id = other.id
    schema.downgrade_schema(empty, "0013")
    with empty.begin() as connection:
        # The downgrade keeps categories; start as a database before it would.
        connection.execute(
            sa.text(
                "DELETE FROM categories WHERE name IN ('Zinsen/Dividenden',"
                " 'Drogerie', 'Tiere', 'Anlage', 'Bausparvertrag', 'Aktien/ETFs',"
                " 'Kinder', 'Tagesgeld', 'Gebühren')"
            )
        )
        # A category of the new set that the user made in between, in other case.
        connection.execute(sa.text("INSERT INTO categories (name) VALUES ('TIERE')"))
        # Without the new source, the contract's category stays as a decision.
        assert connection.execute(
            sa.text("SELECT source FROM category_assignments")
        ).scalars().all() == ["manual"]
        with pytest.raises(sa.exc.IntegrityError), connection.begin_nested():
            connection.execute(
                sa.text(
                    "INSERT INTO category_assignments (transaction_id, category_id,"
                    " source) VALUES (:transaction, :category, 'contract')"
                ),
                {"transaction": other_id, "category": category_id},
            )

    schema.upgrade_schema(empty, "0014")

    with Session(empty) as session:
        categories = session.execute(sa.select(*OLD_CATEGORY)).all()
        by_name = {c.name.casefold(): c for c in categories}
        assert len(by_name) == len(categories)
        assert by_name["zinsen/dividenden"].parent_id == by_name["einkommen"].id
        assert by_name["drogerie"].parent_id is None
        assert by_name["tiere"].name == "TIERE"
        assert by_name["anlage"].parent_id is None
        assert {c.name for c in categories if c.parent_id == by_name["anlage"].id} == {
            "Bausparvertrag",
            "Aktien/ETFs",
            "Kinder",
        }
        session.add(
            CategoryAssignment(
                transaction_id=other_id, category_id=category_id, source="contract"
            )
        )
        session.commit()


def fifteenth_migration_start(engine: sa.Engine) -> None:
    """Upgrade, then return to 0014 with the categories the defaults had there."""
    schema.upgrade_schema(engine)
    schema.downgrade_schema(engine, "0014")
    with engine.begin() as connection:
        # The downgrade keeps categories; start as a database before it would.
        connection.execute(
            sa.text(
                "DELETE FROM categories WHERE parent_id IS NULL AND name IN"
                " ('Handy und Internet', 'Kleidung', 'Gebrauchsgegenstände', 'Spende')"
            )
        )
        connection.execute(
            sa.text(
                "UPDATE categories SET name = 'Freizeit'"
                " WHERE parent_id IS NULL AND name = 'Reisen und Ausflüge'"
            )
        )
        connection.execute(
            sa.text(
                "UPDATE categories SET name = 'Reisen'"
                " WHERE parent_id IS NOT NULL AND name = 'Reisen und Ausflüge'"
            )
        )


def top_level(engine: sa.Engine) -> dict[str, int]:
    with Session(engine) as session:
        return {
            c.name: c.id
            for c in session.execute(
                sa.select(*OLD_CATEGORY).where(Category.parent_id.is_(None))
            )
        }


def test_fifteenth_migration_renames_freizeit_and_adds_top_level_categories(
    empty: sa.Engine,
) -> None:
    fifteenth_migration_start(empty)
    before = top_level(empty)
    # A subcategory of the same name is not the default one and stays.
    with empty.begin() as connection:
        connection.execute(
            sa.text("INSERT INTO categories (name, parent_id) VALUES ('Freizeit', :p)"),
            {"p": before["Sonstiges"]},
        )

    schema.upgrade_schema(empty, "0015")

    after = top_level(empty)
    assert "Freizeit" not in after
    assert after["Reisen und Ausflüge"] == before["Freizeit"]
    assert after["Wohnen"] == before["Wohnen"]
    for name in ("Handy und Internet", "Kleidung", "Gebrauchsgegenstände", "Spende"):
        assert name in after
    with Session(empty) as session:
        children = {
            c.name: c.parent_id
            for c in session.execute(
                sa.select(*OLD_CATEGORY).where(Category.parent_id.is_not(None))
            )
        }
    assert children["Reisen"] == after["Reisen und Ausflüge"]
    assert children["Miete"] == after["Wohnen"]
    assert children["Einrichtung"] == after["Wohnen"]
    assert children["Freizeit"] == after["Sonstiges"]


def test_fifteenth_migration_respects_the_users_own_categories(
    empty: sa.Engine,
) -> None:
    fifteenth_migration_start(empty)
    with empty.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO categories (name) VALUES ('reisen und ausflüge'),"
                " ('KLEIDUNG')"
            )
        )

    schema.upgrade_schema(empty, "0015")

    after = top_level(empty)
    folded = [name.casefold() for name in after]
    assert len(folded) == len(set(folded))
    # The target name is taken, so the user's Freizeit keeps its name.
    assert "Freizeit" in after
    assert "reisen und ausflüge" in after
    assert "KLEIDUNG" in after
    assert "Kleidung" not in after
    assert "Handy und Internet" in after
    assert "Gebrauchsgegenstände" in after
    assert "Spende" in after


def test_sixteenth_migration_adds_the_fourteenth_categories_that_are_missing(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    schema.downgrade_schema(empty, "0015")
    with empty.begin() as connection:
        # As a database that ran an early 0014 without its categories.
        connection.execute(
            sa.text(
                "DELETE FROM categories WHERE name IN ('Zinsen/Dividenden',"
                " 'Drogerie', 'Anlage', 'Bausparvertrag', 'Aktien/ETFs', 'Kinder',"
                " 'Tagesgeld', 'Gebühren')"
            )
        )
        # The user made one of them in between, in other case.
        connection.execute(sa.text("INSERT INTO categories (name) VALUES ('ANLAGE')"))
    with Session(empty) as session:
        before = session.scalar(sa.select(sa.func.count(Category.id)))

    schema.upgrade_schema(empty, "0016")

    with Session(empty) as session:
        categories = session.execute(sa.select(*OLD_CATEGORY)).all()
        by_name = {c.name.casefold(): c for c in categories}
        assert len(by_name) == len(categories)
        assert len(categories) == before + 5
        assert by_name["zinsen/dividenden"].parent_id == by_name["einkommen"].id
        assert by_name["drogerie"].parent_id is None
        assert by_name["tiere"].parent_id is None
        assert by_name["anlage"].name == "ANLAGE"
        assert {c.name for c in categories if c.parent_id == by_name["anlage"].id} == {
            "Bausparvertrag",
            "Aktien/ETFs",
            "Kinder",
        }


def seventeenth_migration_start(engine: sa.Engine) -> None:
    """Upgrade, then return to 0016 with the names that 0015 left."""
    schema.upgrade_schema(engine)
    schema.downgrade_schema(engine, "0016")
    with engine.begin() as connection:
        # The downgrade keeps the names; start as a database before it would.
        connection.execute(
            sa.text(
                "UPDATE categories SET name = 'Reisen' WHERE name ="
                " 'Reisen und Ausflüge' AND parent_id = (SELECT id FROM categories"
                " WHERE parent_id IS NULL AND name = 'Freizeit')"
            )
        )
        connection.execute(
            sa.text(
                "UPDATE categories SET name = 'Reisen und Ausflüge'"
                " WHERE parent_id IS NULL AND name = 'Freizeit'"
            )
        )


def children_of(engine: sa.Engine, parent_id: int) -> dict[str, int]:
    with Session(engine) as session:
        return {
            c.name: c.id
            for c in session.execute(
                sa.select(*OLD_CATEGORY).where(Category.parent_id == parent_id)
            )
        }


def test_seventeenth_migration_names_freizeit_again_and_renames_reisen(
    empty: sa.Engine,
) -> None:
    seventeenth_migration_start(empty)
    before = top_level(empty)
    trips = children_of(empty, before["Reisen und Ausflüge"])

    schema.upgrade_schema(empty)

    after = top_level(empty)
    assert "Reisen und Ausflüge" not in after
    assert after["Freizeit"] == before["Reisen und Ausflüge"]
    children = children_of(empty, after["Freizeit"])
    assert children["Reisen und Ausflüge"] == trips["Reisen"]
    assert "Reisen" not in children
    assert children["Kultur und Hobbys"] == trips["Kultur und Hobbys"]


def test_seventeenth_migration_keeps_a_taken_subcategory_name(
    empty: sa.Engine,
) -> None:
    seventeenth_migration_start(empty)
    parent = top_level(empty)["Reisen und Ausflüge"]
    with empty.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO categories (name, parent_id)"
                " VALUES ('REISEN UND AUSFLÜGE', :parent)"
            ),
            {"parent": parent},
        )

    schema.upgrade_schema(empty)

    assert top_level(empty)["Freizeit"] == parent
    assert {"Reisen", "REISEN UND AUSFLÜGE"} <= set(children_of(empty, parent))


def test_seventeenth_migration_keeps_the_name_if_freizeit_exists(
    empty: sa.Engine,
) -> None:
    seventeenth_migration_start(empty)
    parent = top_level(empty)["Reisen und Ausflüge"]
    with empty.begin() as connection:
        connection.execute(sa.text("INSERT INTO categories (name) VALUES ('freizeit')"))

    schema.upgrade_schema(empty)

    after = top_level(empty)
    assert after["Reisen und Ausflüge"] == parent
    assert "freizeit" in after
    assert "Reisen" in children_of(empty, parent)


def test_seventeenth_migration_adds_anlage_subcategories_and_taxes(
    empty: sa.Engine,
) -> None:
    seventeenth_migration_start(empty)
    with empty.begin() as connection:
        connection.execute(
            sa.text(
                "DELETE FROM categories WHERE name IN ('Tagesgeld', 'Gebühren',"
                " 'Steuern')"
            )
        )
        # The user made one of them in between, in other case.
        connection.execute(
            sa.text(
                "INSERT INTO categories (name, parent_id) SELECT 'TAGESGELD', id"
                " FROM categories WHERE parent_id IS NULL AND name = 'Anlage'"
            )
        )

    schema.upgrade_schema(empty)

    after = top_level(empty)
    assert "Steuern" in after
    anlage = after["Anlage"]
    assert set(children_of(empty, anlage)) == {
        "Bausparvertrag",
        "Aktien/ETFs",
        "Kinder",
        "TAGESGELD",
        "Gebühren",
    }


CONFIRMED_AT = datetime(2026, 4, 5, 6, 7, 8, tzinfo=UTC)


def new_link(**target: object) -> DocumentLink:
    values: dict[str, object] = {
        "document_id": 7,
        "kind": "receipt",
        "confirmed_at": CONFIRMED_AT,
        "title": "Invented receipt",
        "document_date": date(2026, 3, 2),
        "original_checksum": "0123456789abcdef0123456789abcdef",
    }
    return DocumentLink(**(values | target))


def test_eighteenth_migration_keeps_existing_data_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    with Session(empty) as session, session.begin():
        transaction = new_transaction(new_batch())
        session.add(transaction)
        session.flush()
        session.add(new_link(transaction_id=transaction.id))
    schema.downgrade_schema(empty, "0017")
    assert "document_links" not in table_names(empty)

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        assert len(session.scalars(sa.select(Transaction)).all()) == 1
        assert session.scalars(sa.select(DocumentLink)).all() == []


def test_links_point_at_targets_of_every_kind(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        transaction = new_transaction(new_batch())
        series = RecurringSeries(status="confirmed", interval="monthly", currency="EUR")
        contract = Contract(name="Invented insurance")
        session.add_all([transaction, series, contract])
        session.flush()
        session.add_all(
            [
                new_link(transaction_id=transaction.id),
                new_link(transaction_id=transaction.id, document_id=8),
                new_link(series_id=series.id),
                new_link(contract_id=contract.id, kind="contract"),
            ]
        )

    with Session(engine) as session:
        links = session.scalars(sa.select(DocumentLink)).all()
        assert len(links) == 4
        assert links[0].confirmed_at == CONFIRMED_AT


@pytest.mark.parametrize(
    "values",
    [
        {},
        {"transaction_id": 1, "series_id": 1},
        {"transaction_id": 1, "contract_id": 1},
        {"series_id": 1, "contract_id": 1},
        {"transaction_id": 1, "document_id": 0},
        {"transaction_id": 1, "kind": "invoice"},
    ],
)
def test_database_rejects_invalid_links(
    engine: sa.Engine, values: dict[str, object]
) -> None:
    with Session(engine) as session, session.begin():
        session.add_all(
            [
                new_transaction(new_batch()),
                RecurringSeries(status="confirmed", interval="monthly", currency="EUR"),
                Contract(name="Invented insurance"),
            ]
        )
    row = {
        "document_id": 7,
        "kind": "receipt",
        "confirmed_at": CONFIRMED_AT,
    }
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(sa.insert(DocumentLink.__table__).values(**(row | values)))


def test_a_document_is_linked_to_a_target_once(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        transaction = new_transaction(new_batch())
        session.add(transaction)
        session.flush()
        session.add(new_link(transaction_id=transaction.id))
    with (
        pytest.raises(sa.exc.IntegrityError),
        Session(engine) as session,
        session.begin(),
    ):
        session.add(new_link(transaction_id=1))


def test_removing_a_target_removes_its_links(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        series = RecurringSeries(status="confirmed", interval="monthly", currency="EUR")
        contract = Contract(name="Invented insurance")
        session.add_all([series, contract])
        session.flush()
        session.add_all([new_link(series_id=series.id), new_link(contract_id=1)])
    with engine.begin() as connection:
        connection.execute(sa.text("DELETE FROM recurring_series"))
        connection.execute(sa.text("DELETE FROM contracts"))
        count = connection.execute(sa.text("SELECT COUNT(*) FROM document_links"))
        assert count.scalar_one() == 0


def test_nineteenth_migration_keeps_existing_data_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    with Session(empty) as session, session.begin():
        transaction = new_transaction(new_batch())
        session.add(transaction)
        session.flush()
        session.add(new_link(transaction_id=transaction.id))
        session.add(
            DocumentRejection(
                transaction_id=transaction.id, document_id=8, rejected_at=CONFIRMED_AT
            )
        )
        session.add(
            CorrespondentPair(
                counterparty="erfundener laden",
                correspondent_id=3,
                confirmed_at=CONFIRMED_AT,
            )
        )
    schema.downgrade_schema(empty, "0018")
    assert {"document_rejections", "correspondent_pairs"}.isdisjoint(table_names(empty))

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        assert len(session.scalars(sa.select(DocumentLink)).all()) == 1
        assert session.scalars(sa.select(DocumentRejection)).all() == []
        assert session.scalars(sa.select(CorrespondentPair)).all() == []


def test_a_rejection_is_stored_once_and_goes_with_its_transaction(
    engine: sa.Engine,
) -> None:
    with Session(engine) as session, session.begin():
        transaction = new_transaction(new_batch())
        session.add(transaction)
        session.flush()
        session.add(
            DocumentRejection(
                transaction_id=transaction.id, document_id=8, rejected_at=CONFIRMED_AT
            )
        )
    with (
        pytest.raises(sa.exc.IntegrityError),
        Session(engine) as session,
        session.begin(),
    ):
        session.add(
            DocumentRejection(transaction_id=1, document_id=8, rejected_at=CONFIRMED_AT)
        )
    with engine.begin() as connection:
        connection.execute(sa.text("DELETE FROM transaction_sightings"))
        connection.execute(sa.text("DELETE FROM transactions"))
        count = connection.execute(sa.text("SELECT COUNT(*) FROM document_rejections"))
        assert count.scalar_one() == 0


@pytest.mark.parametrize(
    ("table", "values"),
    [
        ("document_rejections", {"transaction_id": 1, "document_id": 0}),
        ("document_rejections", {"transaction_id": 99, "document_id": 8}),
        ("correspondent_pairs", {"counterparty": "", "correspondent_id": 3}),
        ("correspondent_pairs", {"counterparty": "laden", "correspondent_id": 0}),
    ],
)
def test_database_rejects_invalid_suggestion_decisions(
    engine: sa.Engine, table: str, values: dict[str, object]
) -> None:
    with Session(engine) as session, session.begin():
        session.add(new_transaction(new_batch()))
    model = DocumentRejection if table == "document_rejections" else CorrespondentPair
    stamp = "rejected_at" if table == "document_rejections" else "confirmed_at"
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.insert(model.__table__).values(**values, **{stamp: CONFIRMED_AT})
        )


def test_a_correspondent_is_remembered_for_a_counterparty_once(
    engine: sa.Engine,
) -> None:
    def pair() -> CorrespondentPair:
        return CorrespondentPair(
            counterparty="erfundener laden",
            correspondent_id=3,
            confirmed_at=CONFIRMED_AT,
        )

    with Session(engine) as session, session.begin():
        session.add(pair())
    with (
        pytest.raises(sa.exc.IntegrityError),
        Session(engine) as session,
        session.begin(),
    ):
        session.add(pair())


def test_twentieth_migration_keeps_existing_data_and_can_be_reverted(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty)
    with Session(empty) as session, session.begin():
        session.add(Category(name="Invented insurance", needs_proof=True))
        transaction = new_transaction(new_batch())
        session.add(transaction)
        session.flush()
        session.add(
            ProofExemption(
                transaction_id=transaction.id,
                reason="Invented reason",
                exempted_at=CONFIRMED_AT,
            )
        )
    schema.downgrade_schema(empty, "0019")
    assert "proof_exemptions" not in table_names(empty)

    schema.upgrade_schema(empty)

    with Session(empty) as session:
        category = session.scalars(
            sa.select(Category).where(Category.name == "Invented insurance")
        ).one()
        assert category.needs_proof is False
        assert len(session.scalars(sa.select(Transaction)).all()) == 1
        assert session.scalars(sa.select(ProofExemption)).all() == []


def test_categories_need_no_proof_by_default(engine: sa.Engine) -> None:
    with Session(engine) as session:
        assert not any(c.needs_proof for c in session.scalars(sa.select(Category)))


@pytest.mark.parametrize(
    "values",
    [
        {"transaction_id": 1, "reason": ""},
        {"transaction_id": 99, "reason": "Invented reason"},
    ],
)
def test_database_rejects_invalid_exemptions(
    engine: sa.Engine, values: dict[str, object]
) -> None:
    with Session(engine) as session, session.begin():
        session.add(new_transaction(new_batch()))
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.insert(ProofExemption.__table__).values(
                **values, exempted_at=CONFIRMED_AT
            )
        )


def test_twenty_first_migration_allows_building_savings_and_keeps_the_data(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty, "0020")
    # The models describe the latest schema, which this one is not yet.
    with empty.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO accounts (id, name, type) VALUES (1, 'Invented', 'checking')"
        )
        connection.exec_driver_sql(
            "INSERT INTO import_batches "
            "(id, account_id, source_name, source_format, imported_at) "
            "VALUES (1, 1, 'invented', 'invented', '2026-03-04 05:06:07')"
        )
        connection.exec_driver_sql(
            "INSERT INTO transactions "
            "(account_id, import_batch_id, status, amount_minor, currency, "
            "booking_date) VALUES (1, 1, 'booked', -1234, 'EUR', '2026-03-01')"
        )

    schema.upgrade_schema(empty)

    with Session(empty) as session, session.begin():
        assert session.scalars(sa.select(Account.type)).all() == [AccountType.CHECKING]
        assert len(session.scalars(sa.select(Transaction)).all()) == 1
        session.add(new_transaction(new_batch("Invented savings")))
        session.flush()
        session.scalars(
            sa.select(Account).where(Account.name == "Invented savings")
        ).one().type = AccountType.BUILDING_SAVINGS


def test_references_to_accounts_still_hold_after_the_rebuild(
    engine: sa.Engine,
) -> None:
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO import_batches "
            "(account_id, source_name, source_format, imported_at) "
            "VALUES (999, 'invented', 'invented', '2026-03-04 05:06:07')"
        )


def test_twenty_first_migration_turns_building_savings_into_settlement_on_revert(
    engine: sa.Engine,
) -> None:
    with Session(engine) as session, session.begin():
        batch = new_batch("Invented savings")
        batch.account.type = AccountType.BUILDING_SAVINGS
        session.add(new_transaction(batch))
        session.flush()
        session.add(
            BuildingSavingsTerms(account_id=batch.account.id, tariff="Invented")
        )

    schema.downgrade_schema(engine, "0020")

    assert "building_savings_terms" not in table_names(engine)
    with engine.connect() as connection:
        rows = connection.exec_driver_sql("SELECT type FROM accounts").all()
        assert rows == [("settlement",)]
        assert connection.exec_driver_sql("SELECT count(*) FROM transactions").scalar()
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.exec_driver_sql("UPDATE accounts SET type = 'building_savings'")


@pytest.mark.parametrize(
    "values",
    [
        {"account_id": 99},
        {"contract_sum_minor": 1000},
        {"contract_sum_currency": "EUR"},
        {"contract_sum_minor": 0, "contract_sum_currency": "EUR"},
        {"contract_sum_minor": -1, "contract_sum_currency": "EUR"},
        {"contract_sum_minor": 1000, "contract_sum_currency": "eur"},
        {"tariff": ""},
        {"rating_figure": Decimal("12.5")},
        {"rating_date": date(2026, 12, 31)},
    ],
)
def test_database_rejects_invalid_building_savings_terms(
    engine: sa.Engine, values: dict[str, object]
) -> None:
    with Session(engine) as session, session.begin():
        batch = new_batch()
        batch.account.type = AccountType.BUILDING_SAVINGS
        session.add(batch)
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.insert(BuildingSavingsTerms.__table__).values({"account_id": 1} | values)
        )


def test_terms_go_with_their_account(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        account = Account(name="Invented", type=AccountType.BUILDING_SAVINGS)
        session.add(account)
        session.flush()
        session.add(
            BuildingSavingsTerms(
                account_id=account.id,
                contract_sum_minor=1_000_000,
                contract_sum_currency="EUR",
                tariff="Invented tariff",
                contract_start=date(2020, 1, 1),
                interest_rate=Decimal("0.10"),
                rating_figure=Decimal("123.456"),
                rating_date=date(2026, 12, 31),
            )
        )

    with engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM accounts")

    with Session(engine) as session:
        assert session.scalars(sa.select(BuildingSavingsTerms)).all() == []


def test_migration_fails_if_it_would_leave_a_broken_reference(
    empty: sa.Engine,
) -> None:
    schema.upgrade_schema(empty, "0020")
    with empty.connect() as connection:
        driver = connection.connection.dbapi_connection
        driver.execute("PRAGMA foreign_keys = OFF")
        driver.execute(
            "INSERT INTO import_batches "
            "(account_id, source_name, source_format, imported_at) "
            "VALUES (999, 'invented', 'invented', '2026-03-04 05:06:07')"
        )
        driver.execute("PRAGMA foreign_keys = ON")

    with pytest.raises(errors.MigrationFailed):
        schema.upgrade_schema(empty)

    assert "building_savings_terms" not in table_names(empty)


def test_twenty_second_migration_can_be_reverted(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        account = Account(name="Invented", type=AccountType.CHECKING)
        session.add(account)
        session.flush()
        session.add(empty_period(account.id))

    schema.downgrade_schema(engine, "0021")

    assert table_names(engine) == TABLES - {
        "empty_periods",
        "security_isins",
        "security_prices",
    } | {"alembic_version"}


def test_twenty_third_migration_can_be_reverted(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        session.add(
            SecurityPrice(
                symbol="ZZ00INVENT01",
                currency="EUR",
                day=date(2026, 7, 3),
                price=Decimal("112.34"),
                exchange="XETRA",
                fetched_at=IMPORTED_AT,
            )
        )

    schema.downgrade_schema(engine, "0022")

    assert table_names(engine) == TABLES - {"security_isins", "security_prices"} | {
        "alembic_version"
    }
    schema.upgrade_schema(engine)
    assert table_names(engine) == TABLES | {"alembic_version"}


def test_twenty_fourth_migration_can_be_reverted(engine: sa.Engine) -> None:
    schema.downgrade_schema(engine, "0023")

    columns = {c["name"] for c in sa.inspect(engine).get_columns("security_prices")}
    assert "converted_from" not in columns
    schema.upgrade_schema(engine)
    columns = {c["name"] for c in sa.inspect(engine).get_columns("security_prices")}
    assert "converted_from" in columns


def empty_period(account_id: int) -> EmptyPeriod:
    return EmptyPeriod(
        account_id=account_id,
        start=date(2026, 1, 1),
        end=date(2026, 1, 2),
        confirmed_at=datetime(2026, 3, 4, 5, 6, 7, tzinfo=UTC),
    )


@pytest.mark.parametrize(
    "values",
    [{"account_id": 99}, {"start": date(2026, 1, 3)}],
)
def test_database_rejects_invalid_empty_periods(
    engine: sa.Engine, values: dict[str, object]
) -> None:
    with Session(engine) as session, session.begin():
        session.add(Account(name="Invented", type=AccountType.CHECKING))
    row = {
        "account_id": 1,
        "start": date(2026, 1, 1),
        "end": date(2026, 1, 2),
        "confirmed_at": datetime(2026, 3, 4, 5, 6, 7, tzinfo=UTC),
    }
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.execute(sa.insert(EmptyPeriod.__table__).values(row | values))


def test_empty_periods_go_with_their_account(engine: sa.Engine) -> None:
    with Session(engine) as session, session.begin():
        account = Account(name="Invented", type=AccountType.CHECKING)
        session.add(account)
        session.flush()
        session.add(empty_period(account.id))

    with engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM accounts")

    with Session(engine) as session:
        assert session.scalars(sa.select(EmptyPeriod)).all() == []


def test_twenty_fifth_migration_can_be_reverted(engine: sa.Engine) -> None:
    schema.downgrade_schema(engine, "0024")
    with engine.connect() as connection:
        columns = {
            c["name"] for c in sa.inspect(connection).get_columns("transactions")
        }
    assert "cost_minor" not in columns

    schema.upgrade_schema(engine)


def test_twenty_sixth_migration_can_be_reverted(engine: sa.Engine) -> None:
    schema.downgrade_schema(engine, "0025")
    assert table_names(engine) == TABLES - {"security_isins"} | {"alembic_version"}

    schema.upgrade_schema(engine)
    assert table_names(engine) == TABLES | {"alembic_version"}


def test_twenty_seventh_migration_allows_savings_and_keeps_the_data(
    engine: sa.Engine,
) -> None:
    schema.downgrade_schema(engine, "0026")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO accounts (id, name, type) "
            "VALUES (1, 'Invented', 'building_savings')"
        )
        connection.exec_driver_sql(
            "INSERT INTO building_savings_terms (account_id, tariff) "
            "VALUES (1, 'Invented')"
        )

    schema.upgrade_schema(engine)

    with Session(engine) as session, session.begin():
        assert session.scalars(sa.select(Account.type)).all() == [
            AccountType.BUILDING_SAVINGS
        ]
        assert len(session.scalars(sa.select(BuildingSavingsTerms)).all()) == 1
        session.add(Account(name="Invented savings", type=AccountType.SAVINGS))


def test_twenty_seventh_migration_turns_savings_into_settlement_on_revert(
    engine: sa.Engine,
) -> None:
    with Session(engine) as session, session.begin():
        batch = new_batch("Invented savings")
        batch.account.type = AccountType.SAVINGS
        session.add(new_transaction(batch))

    schema.downgrade_schema(engine, "0026")

    with engine.connect() as connection:
        rows = connection.exec_driver_sql("SELECT type FROM accounts").all()
        assert rows == [("settlement",)]
        assert connection.exec_driver_sql("SELECT count(*) FROM transactions").scalar()
    with pytest.raises(sa.exc.IntegrityError), engine.begin() as connection:
        connection.exec_driver_sql("UPDATE accounts SET type = 'savings'")
