import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient

from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
TYPES = ["checking", "credit_card", "settlement", "securities", "building_savings"]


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


def create(client: TestClient, name: str, type_: str = "checking") -> dict:
    response = client.post("/api/accounts", json={"name": name, "type": type_})
    assert response.status_code == 201
    return response.json()


def test_there_are_no_accounts_at_first(client: TestClient) -> None:
    response = client.get("/api/accounts")

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("type_", TYPES)
def test_account_of_every_type_can_be_created(client: TestClient, type_: str) -> None:
    created = create(client, "Invented account", type_)

    assert created == {"id": created["id"], "name": "Invented account", "type": type_}
    assert client.get("/api/accounts").json() == [created]


def test_accounts_are_listed_in_creation_order(client: TestClient) -> None:
    created = [create(client, name) for name in ["Zulu", "Alpha"]]

    assert client.get("/api/accounts").json() == created


def test_surrounding_spaces_are_removed(client: TestClient) -> None:
    assert create(client, "  Invented  ")["name"] == "Invented"


def test_account_can_be_renamed(client: TestClient) -> None:
    account = create(client, "Old name", "securities")
    other = create(client, "Other")

    response = client.patch(
        f"/api/accounts/{account['id']}", json={"name": " Neuer Name "}
    )

    renamed = account | {"name": "Neuer Name"}
    assert response.status_code == 200
    assert response.json() == renamed
    assert client.get("/api/accounts").json() == [renamed, other]


def test_renaming_an_unknown_account_fails(client: TestClient) -> None:
    response = client.patch("/api/accounts/999", json={"name": "Invented"})

    assert response.status_code == 404
    assert response.json() == {"detail": "account_not_found"}


@pytest.mark.parametrize("account_id", ["0", "-1", "abc", str(2**63)])
def test_impossible_account_ids_are_rejected(
    client: TestClient, account_id: str
) -> None:
    response = client.patch(f"/api/accounts/{account_id}", json={"name": "Invented"})

    assert response.status_code == 422


INVALID_NAMES = ["", "   ", "x" * 101, "a\nb", "a\x00b"]


@pytest.mark.parametrize("name", INVALID_NAMES)
def test_invalid_names_are_rejected(client: TestClient, name: str) -> None:
    account = create(client, "Kept")

    created = client.post("/api/accounts", json={"name": name, "type": "checking"})
    renamed = client.patch(f"/api/accounts/{account['id']}", json={"name": name})

    assert created.status_code == renamed.status_code == 422
    assert client.get("/api/accounts").json() == [account]


@pytest.mark.parametrize(
    "body",
    [
        b'{"name": "\\ud800", "type": "checking"}',
        b'{"name": 5, "type": "checking"}',
        b'{"name": null, "type": "checking"}',
        b'{"name": "Invented"}',
        b'{"type": "checking"}',
        b'{"name": "Invented", "type": "savings"}',
        b'{"name": "Invented", "type": "checking", "balance": 1}',
        b"[]",
        b"{",
    ],
)
def test_invalid_account_data_is_rejected(client: TestClient, body: bytes) -> None:
    response = client.post(
        "/api/accounts", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert client.get("/api/accounts").json() == []


def test_type_cannot_be_changed(client: TestClient) -> None:
    account = create(client, "Invented")

    response = client.patch(
        f"/api/accounts/{account['id']}",
        json={"name": "New", "type": "securities"},
    )

    assert response.status_code == 422
    assert client.get("/api/accounts").json() == [account]


@pytest.mark.parametrize(
    "body",
    [
        {"name": "Invented Secret", "type": "Invented Secret"},
        {"name": "Invented", "type": "checking", "Invented Secret": 1},
    ],
)
def test_rejections_repeat_nothing_that_was_sent(
    client: TestClient, body: dict
) -> None:
    response = client.post("/api/accounts", json=body)

    assert response.status_code == 422
    assert "Invented Secret" not in response.text


def test_foreign_origin_creates_nothing(client: TestClient) -> None:
    response = client.post(
        "/api/accounts",
        json={"name": "Invented", "type": "checking"},
        headers={"Origin": "http://attacker.invalid"},
    )

    assert response.status_code == 403
    assert client.get("/api/accounts").json() == []


def test_app_without_a_database_has_no_accounts_route() -> None:
    client = TestClient(create_app(), base_url=BASE)

    assert client.get("/api/accounts").status_code == 404
