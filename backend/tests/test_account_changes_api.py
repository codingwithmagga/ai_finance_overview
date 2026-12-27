"""Editing and deleting accounts, from API to database."""

from datetime import UTC, date, datetime

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_imports_api import (
    BAKERY,
    RENT,
    SALARY,
    run_import,
    statement,
)

from finance_overview import demo
from finance_overview.main import create_app
from finance_overview.money import Money
from finance_overview.statements import TransactionStatus
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.models import (
    Account,
    BuildingSavingsTerms,
    ImportBatch,
    RecurringMember,
    RecurringSeries,
    Transaction,
    TransactionSighting,
    Transfer,
    TransferMember,
)
from finance_overview.storage.schema import upgrade_schema

INTERCHANGEABLE = ["checking", "savings", "settlement", "building_savings"]
OWN_FIELDS = ["credit_card", "securities"]
IMPORTED_AT = datetime(2026, 3, 4, 5, 6, 7, tzinfo=UTC)
BASE = "http://127.0.0.1:8000"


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


def create(client: TestClient, type_: str = "checking", name: str = "Invented") -> int:
    response = client.post("/api/accounts", json={"name": name, "type": type_})
    assert response.status_code == 201
    return response.json()["id"]


def change(client: TestClient, account: int, **body: object):
    return client.patch(f"/api/accounts/{account}", json=body)


def deletion(client: TestClient, account: int) -> dict:
    response = client.get(f"/api/accounts/{account}/deletion")
    assert response.status_code == 200, response.json()
    return response.json()


def delete(client: TestClient, account: int, token: str):
    return client.delete(f"/api/accounts/{account}", params={"token": token})


def listed(client: TestClient) -> list[dict]:
    return client.get("/api/accounts").json()


def counts(engine: sa.Engine) -> dict[str, int]:
    with Session(engine) as session:
        return {
            model.__tablename__: session.scalar(
                sa.select(sa.func.count()).select_from(model)
            )
            for model in (Account, ImportBatch, Transaction, TransactionSighting)
        }


def add_transaction(engine: sa.Engine, account: int) -> None:
    """Stored directly, as files of every type would need their own format."""
    with Session(engine) as session, session.begin():
        batch = ImportBatch(
            account_id=account,
            source_name="invented.csv",
            source_format="invented",
            imported_at=IMPORTED_AT,
        )
        session.add(batch)
        session.flush()
        session.add(
            Transaction(
                account_id=account,
                import_batch_id=batch.id,
                source_position=1,
                status=TransactionStatus.BOOKED,
                amount=Money(-100, "EUR"),
                booking_date=date(2026, 1, 1),
            )
        )


# Editing


def test_name_and_type_change_together(client: TestClient) -> None:
    account = create(client)

    response = change(client, account, name=" Bausparen ", type="building_savings")

    expected = {"id": account, "name": "Bausparen", "type": "building_savings"}
    assert response.status_code == 200
    assert response.json() == expected
    assert listed(client) == [expected]


def test_type_changes_alone(client: TestClient) -> None:
    account = create(client, name="Kept")

    response = change(client, account, type="settlement")

    assert response.json() == {"id": account, "name": "Kept", "type": "settlement"}


@pytest.mark.parametrize("old", INTERCHANGEABLE)
@pytest.mark.parametrize("new", INTERCHANGEABLE)
def test_type_changes_freely_where_transactions_mean_the_same(
    client: TestClient, old: str, new: str
) -> None:
    account = create(client, old)
    run_import(client, statement(RENT), account)

    response = change(client, account, type=new)

    assert response.status_code == 200, response.json()
    assert response.json()["type"] == new


@pytest.mark.parametrize(
    ("old", "new"),
    [
        *((old, new) for old in OWN_FIELDS for new in INTERCHANGEABLE),
        *((old, new) for old in INTERCHANGEABLE for new in OWN_FIELDS),
        ("credit_card", "securities"),
        ("securities", "credit_card"),
    ],
)
def test_type_with_fields_of_its_own_changes_only_while_empty(
    client: TestClient, engine: sa.Engine, old: str, new: str
) -> None:
    empty = create(client, old, "Empty")
    used = create(client, old, "Used")
    add_transaction(engine, used)

    assert change(client, empty, type=new).status_code == 200
    refused = change(client, used, name="Renamed", type=new)

    assert refused.status_code == 409
    assert refused.json() == {"detail": "account_type_locked"}
    assert listed(client)[1] == {"id": used, "name": "Used", "type": old}


def test_leaving_building_savings_removes_the_terms(
    client: TestClient, engine: sa.Engine
) -> None:
    account = create(client, "building_savings")
    terms = {"tariff": "Invented tariff", "contract_start": "2020-01-01"}
    assert client.put(f"/api/building-savings/{account}", json=terms).status_code == 200

    assert change(client, account, type="settlement").status_code == 200
    assert change(client, account, type="building_savings").status_code == 200

    with Session(engine) as session:
        assert session.scalars(sa.select(BuildingSavingsTerms)).all() == []
    (listed_savings,) = client.get("/api/building-savings").json()
    assert listed_savings["tariff"] is None


def test_keeping_the_type_keeps_the_terms(client: TestClient) -> None:
    account = create(client, "building_savings")
    client.put(f"/api/building-savings/{account}", json={"tariff": "Invented"})

    change(client, account, name="Renamed", type="building_savings")

    assert client.get("/api/building-savings").json()[0]["tariff"] == "Invented"


@pytest.mark.parametrize(
    "body",
    [{}, {"name": None}, {"type": None}, {"type": "unknown"}, {"balance": 1}],
)
def test_invalid_changes_are_rejected(client: TestClient, body: dict) -> None:
    account = create(client)

    response = client.patch(f"/api/accounts/{account}", json=body)

    assert response.status_code == 422
    assert listed(client) == [{"id": account, "name": "Invented", "type": "checking"}]


def test_changing_an_unknown_account_fails(client: TestClient) -> None:
    response = change(client, 99, type="settlement")

    assert response.status_code == 404
    assert response.json() == {"detail": "account_not_found"}


# Overview


def test_summary_counts_imports_and_transactions(client: TestClient) -> None:
    used = create(client, name="Used")
    empty = create(client, "securities", "Empty")
    run_import(client, statement(RENT, SALARY), used)
    run_import(client, statement(SALARY, BAKERY), used)

    response = client.get("/api/accounts/summary")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": used,
            "name": "Used",
            "type": "checking",
            "import_count": 2,
            "transaction_count": 3,
        },
        {
            "id": empty,
            "name": "Empty",
            "type": "securities",
            "import_count": 0,
            "transaction_count": 0,
        },
    ]


# Deleting


def test_empty_account_is_deleted_after_its_preview(client: TestClient) -> None:
    kept = create(client, name="Kept")
    account = create(client, name="Mistake")

    plan = deletion(client, account)
    response = delete(client, account, plan["token"])

    assert plan == {
        "imports": 0,
        "transactions": 0,
        "manual_changes": 0,
        "transfers": 0,
        "series": 0,
        "unlinked_contracts": [],
        "document_links": 0,
        "series_losing_documents": [],
        "has_terms": False,
        "token": plan["token"],
    }
    assert response.status_code == 204
    assert [a["id"] for a in listed(client)] == [kept]


def test_account_goes_with_its_imports_and_their_transactions(
    client: TestClient, engine: sa.Engine
) -> None:
    other = create(client, name="Other")
    run_import(client, statement(BAKERY, iban=None), other)
    before = counts(engine)
    account = create(client, "building_savings")
    run_import(client, statement(RENT, SALARY), account)
    run_import(client, statement(SALARY, BAKERY), account)
    client.put(f"/api/building-savings/{account}", json={"tariff": "Invented"})

    plan = deletion(client, account)
    assert delete(client, account, plan["token"]).status_code == 204

    assert (plan["imports"], plan["transactions"], plan["has_terms"]) == (2, 3, True)
    assert counts(engine) == before
    with Session(engine) as session:
        assert session.scalars(sa.select(BuildingSavingsTerms)).all() == []


def test_files_of_a_deleted_account_can_be_imported_again(
    client: TestClient,
) -> None:
    account = create(client)
    data = statement(RENT, SALARY)
    run_import(client, data, account)
    delete(client, account, deletion(client, account)["token"])

    again = create(client, name="New")

    assert run_import(client, data, again)["transaction_count"] == 2


def test_nothing_is_deleted_with_a_wrong_token(
    client: TestClient, engine: sa.Engine
) -> None:
    account = create(client)
    run_import(client, statement(RENT), account)
    before = counts(engine)

    response = delete(client, account, "0" * 64)

    assert response.status_code == 409
    assert response.json() == {"detail": "account_changed"}
    assert counts(engine) == before


@pytest.mark.parametrize("token", [None, "short", "0" * 65])
def test_deletion_needs_a_token(client: TestClient, token: str | None) -> None:
    account = create(client)

    params = {} if token is None else {"token": token}
    response = client.delete(f"/api/accounts/{account}", params=params)

    assert response.status_code == 422
    assert len(listed(client)) == 1


def test_nothing_is_deleted_after_a_later_import(
    client: TestClient, engine: sa.Engine
) -> None:
    account = create(client)
    run_import(client, statement(RENT), account)
    token = deletion(client, account)["token"]
    run_import(client, statement(BAKERY), account)
    before = counts(engine)

    assert delete(client, account, token).status_code == 409
    assert counts(engine) == before


def test_nothing_is_deleted_after_the_account_changed(client: TestClient) -> None:
    account = create(client)
    token = deletion(client, account)["token"]
    change(client, account, name="Renamed")

    assert delete(client, account, token).status_code == 409
    assert listed(client)[0]["name"] == "Renamed"


def test_nothing_is_deleted_after_a_change_by_hand(
    client: TestClient, engine: sa.Engine
) -> None:
    account = create(client)
    run_import(client, statement(RENT), account)
    with Session(engine) as session, session.begin():
        session.execute(
            sa.update(Transaction).values(changed_manually_at=sa.func.datetime("now"))
        )
    token = deletion(client, account)["token"]
    assert deletion(client, account)["manual_changes"] == 1
    with Session(engine) as session, session.begin():
        session.execute(
            sa.update(Transaction).values(
                changed_manually_at=sa.func.datetime("now", "+1 minute")
            )
        )

    assert delete(client, account, token).status_code == 409


def test_unknown_account_has_no_deletion(client: TestClient) -> None:
    assert client.get("/api/accounts/99/deletion").status_code == 404
    response = delete(client, 99, "0" * 64)

    assert response.status_code == 404
    assert response.json() == {"detail": "account_not_found"}


def test_transfers_and_series_lose_the_deleted_side(
    client: TestClient, engine: sa.Engine
) -> None:
    demo.fill_if_empty(engine, date(2026, 3, 15))
    with Session(engine) as session:
        card = session.scalar(
            sa.select(Account.id).where(Account.name == "Kreditkarte (Demo)")
        )
        others = session.scalar(
            sa.select(sa.func.count(Transaction.id)).where(
                Transaction.account_id != card
            )
        )

    plan = deletion(client, card)
    assert plan["transfers"] > 0
    assert delete(client, card, plan["token"]).status_code == 204

    with Session(engine) as session:
        assert session.get(Account, card) is None
        remaining = session.scalar(sa.select(sa.func.count(Transaction.id)))
        assert remaining == others
        members = sa.select(sa.func.count()).where(
            TransferMember.transfer_id == Transfer.id
        )
        assert (
            session.scalars(
                sa.select(Transfer).where(members.scalar_subquery() < Transfer.size)
            ).all()
            == []
        )
        assert (
            session.scalars(
                sa.select(RecurringSeries).where(
                    ~sa.exists().where(RecurringMember.series_id == RecurringSeries.id)
                )
            ).all()
            == []
        )
