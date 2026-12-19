"""Merging one category into another, with its preview and refusals."""

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from test_imports_api import (
    BAKERY,
    BOOKS,
    FUEL,
    RENT,
    SALARY,
    new_account,
    run_import,
    statement,
)
from test_rules_api import (
    BASE,
    category_id,
    category_of,
    contains,
    new_category,
    new_rule,
    transaction_id,
)

from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema

CONTRACT = {
    "name": "Invented flat",
    "renewal": "indefinite",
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


@pytest.fixture
def filled(client: TestClient) -> int:
    account = new_account(client)
    run_import(client, statement(RENT, SALARY, BAKERY, BOOKS, FUEL), account)
    return account


def plan(client: TestClient, source: int, target: int) -> dict:
    response = client.get(
        f"/api/categories/{source}/merge", params={"target_id": target}
    )
    assert response.status_code == 200, response.json()
    return response.json()


def merge(client: TestClient, source: int, target: int, token: str | None = None):
    if token is None:
        token = plan(client, source, target)["token"]
    return client.post(
        f"/api/categories/{source}/merge",
        json={"target_id": target, "token": token},
    )


def categories(client: TestClient) -> list[dict]:
    return client.get("/api/categories").json()


def assign(client: TestClient, name: str, category: int) -> None:
    response = client.put(
        f"/api/transactions/{transaction_id(client, name)}/category",
        json={"category_id": category},
    )
    assert response.status_code == 200, response.json()


def new_contract(client: TestClient, category: int) -> int:
    response = client.post("/api/contracts", json=CONTRACT | {"category_id": category})
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def contract_category(client: TestClient, contract: int) -> int | None:
    items = client.get("/api/contracts").json()["items"]
    return next(c["category_id"] for c in items if c["id"] == contract)


def test_merging_moves_transactions_rules_and_contracts(
    client: TestClient, filled: int
) -> None:
    rent, other = category_id(client, "Miete"), category_id(client, "Sonstiges")
    first = new_rule(client, other, contains("counterparty", "tankstelle"))
    rule = new_rule(client, rent, contains("counterparty", "hausverwaltung"))
    assign(client, "Buchladen Eselsohr", rent)
    contract = new_contract(client, rent)

    response = merge(client, rent, other)

    assert response.status_code == 200, response.json()
    assert response.json() == {"moved_transactions": 2, "moved_rules": 1}
    assert "Miete" not in {c["name"] for c in categories(client)}
    assert category_of(client, "Hausverwaltung Muster") == {
        "category_id": other,
        "source": "rule",
        "rule_id": rule,
    }
    # A decision by hand stays one.
    assert category_of(client, "Buchladen Eselsohr") == {
        "category_id": other,
        "source": "manual",
        "rule_id": None,
    }
    # The rules keep their order.
    rules = client.get("/api/rules").json()
    assert [(r["id"], r["category_id"]) for r in rules] == [
        (first, other),
        (rule, other),
    ]
    assert contract_category(client, contract) == other


def test_the_target_keeps_its_name_place_and_proof_setting(client: TestClient) -> None:
    rent, home = category_id(client, "Miete"), category_id(client, "Wohnen")
    target = new_category(client, "Garage", home)
    client.patch(f"/api/categories/{rent}", json={"needs_proof": True})

    merge(client, rent, target)

    [kept] = [c for c in categories(client) if c["id"] == target]
    assert kept["name"] == "Garage"
    assert kept["parent_id"] == home
    assert kept["needs_proof"] is False


def test_subcategories_move_under_the_target_and_same_names_are_joined(
    client: TestClient, filled: int
) -> None:
    home, rent = category_id(client, "Wohnen"), category_id(client, "Miete")
    utilities = category_id(client, "Nebenkosten")
    target = new_category(client, "Zuhause")
    target_rent = new_category(client, "MIETE", target)
    assign(client, "Buchladen Eselsohr", rent)
    assign(client, "Bäckerei Körnchen", home)
    rule = new_rule(client, rent, contains("counterparty", "hausverwaltung"))

    response = merge(client, home, target)

    assert response.status_code == 200, response.json()
    assert response.json() == {"moved_transactions": 3, "moved_rules": 1}
    by_id = {c["id"]: c for c in categories(client)}
    assert home not in by_id and rent not in by_id
    # Moved as they are, with their own id.
    assert by_id[utilities]["parent_id"] == target
    assert {c["name"] for c in by_id.values() if c["parent_id"] == target} == {
        "MIETE",
        "Nebenkosten",
        "Strom und Heizung",
        "Einrichtung",
    }
    assert category_of(client, "Buchladen Eselsohr")["category_id"] == target_rent
    assert category_of(client, "Bäckerei Körnchen")["category_id"] == target
    assert category_of(client, "Hausverwaltung Muster") == {
        "category_id": target_rent,
        "source": "rule",
        "rule_id": rule,
    }


def test_preview_tells_what_moves_and_changes_nothing(
    client: TestClient, filled: int
) -> None:
    home, rent = category_id(client, "Wohnen"), category_id(client, "Miete")
    target = new_category(client, "Zuhause")
    new_category(client, "Miete", target)
    assign(client, "Buchladen Eselsohr", rent)
    new_rule(client, home, contains("counterparty", "hausverwaltung"))
    new_contract(client, rent)
    before = categories(client)

    preview = plan(client, home, target)

    assert preview == {
        "transactions": 2,
        "manual_transactions": 1,
        "rules": 1,
        "contracts": 1,
        "moved_subcategories": ["Einrichtung", "Nebenkosten", "Strom und Heizung"],
        "joined_subcategories": ["Miete"],
        "loses_proof": False,
        "token": preview["token"],
    }
    assert len(preview["token"]) == 64
    assert categories(client) == before


@pytest.mark.parametrize(
    ("source_proof", "target_proof", "loses"),
    [(True, False, True), (True, True, False), (False, False, False)],
)
def test_preview_warns_when_proof_would_no_longer_be_needed(
    client: TestClient, source_proof: bool, target_proof: bool, loses: bool
) -> None:
    source, target = category_id(client, "Miete"), category_id(client, "Sonstiges")
    client.patch(f"/api/categories/{source}", json={"needs_proof": source_proof})
    client.patch(f"/api/categories/{target}", json={"needs_proof": target_proof})

    assert plan(client, source, target)["loses_proof"] is loses


def test_preview_warns_when_moved_subcategories_lose_inherited_proof(
    client: TestClient,
) -> None:
    home = category_id(client, "Wohnen")
    target = new_category(client, "Zuhause")
    client.patch(f"/api/categories/{home}", json={"needs_proof": True})

    assert plan(client, home, target)["loses_proof"] is True


def test_merging_is_refused_when_something_changed_since_the_preview(
    client: TestClient, filled: int
) -> None:
    rent, other = category_id(client, "Miete"), category_id(client, "Sonstiges")
    token = plan(client, rent, other)["token"]
    assign(client, "Buchladen Eselsohr", rent)

    response = merge(client, rent, other, token)

    assert response.status_code == 409
    assert response.json() == {"detail": "category_changed"}
    assert category_id(client, "Miete") == rent
    assert category_of(client, "Buchladen Eselsohr")["category_id"] == rent


def test_merging_is_refused_after_a_rename_of_the_target(client: TestClient) -> None:
    rent, other = category_id(client, "Miete"), category_id(client, "Sonstiges")
    token = plan(client, rent, other)["token"]
    client.patch(f"/api/categories/{other}", json={"name": "Anderes"})

    response = merge(client, rent, other, token)

    assert response.json() == {"detail": "category_changed"}


def test_merging_twice_with_one_preview_is_refused(client: TestClient) -> None:
    rent, other = category_id(client, "Miete"), category_id(client, "Sonstiges")
    token = plan(client, rent, other)["token"]
    merge(client, rent, other, token)

    response = merge(client, rent, other, token)

    assert response.status_code == 404
    assert response.json() == {"detail": "category_not_found"}


@pytest.mark.parametrize(
    ("source", "target", "status", "code"),
    [
        ("Miete", "Miete", 409, "invalid_merge_target"),
        ("Wohnen", "Miete", 409, "invalid_merge_target"),
        ("Wohnen", "Tanken", 409, "category_too_deep"),
    ],
)
def test_disallowed_merges_are_refused_and_change_nothing(
    client: TestClient, source: str, target: str, status: int, code: str
) -> None:
    source_id, target_id = category_id(client, source), category_id(client, target)
    before = categories(client)

    preview = client.get(
        f"/api/categories/{source_id}/merge", params={"target_id": target_id}
    )
    merged = client.post(
        f"/api/categories/{source_id}/merge",
        json={"target_id": target_id, "token": "0" * 64},
    )

    assert (preview.status_code, preview.json()) == (status, {"detail": code})
    assert (merged.status_code, merged.json()) == (status, {"detail": code})
    assert categories(client) == before


def test_unknown_categories_are_refused(client: TestClient) -> None:
    rent = category_id(client, "Miete")

    unknown_target = client.get(
        f"/api/categories/{rent}/merge", params={"target_id": 9999}
    )
    unknown_source = client.get(
        "/api/categories/9999/merge", params={"target_id": rent}
    )

    assert unknown_target.json() == {"detail": "category_not_found"}
    assert unknown_source.json() == {"detail": "category_not_found"}


@pytest.mark.parametrize(
    "body",
    [
        {"target_id": 1},
        {"target_id": 1, "token": "short"},
        {"target_id": "1", "token": "0" * 64},
        {"target_id": 1, "token": "0" * 64, "extra": True},
    ],
)
def test_invalid_merge_requests_are_rejected(client: TestClient, body: dict) -> None:
    rent = category_id(client, "Miete")

    response = client.post(f"/api/categories/{rent}/merge", json=body)

    assert response.status_code == 422
