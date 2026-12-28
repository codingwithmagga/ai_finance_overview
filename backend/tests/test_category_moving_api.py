"""Moving a category below another one or to the top level."""

import pytest
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from test_imports_api import BAKERY, RENT, new_account, run_import, statement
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


@pytest.fixture
def client(key_store: MemoryKeyStore) -> TestClient:
    engine = open_database(profiles.demo_profile(), key_store)
    upgrade_schema(engine)
    return TestClient(
        create_app(database=engine), base_url=BASE, headers={"Origin": BASE}
    )


def move(client: TestClient, category: int, parent: int | None):
    return client.post(f"/api/categories/{category}/move", json={"parent_id": parent})


def parents(client: TestClient) -> dict[int, int | None]:
    return {c["id"]: c["parent_id"] for c in client.get("/api/categories").json()}


def test_a_subcategory_moves_to_another_parent_and_to_the_top(
    client: TestClient,
) -> None:
    first = new_category(client, "Erste")
    second = new_category(client, "Zweite")
    child = new_category(client, "Kind", first)

    below = move(client, child, second)
    assert below.status_code == 200
    assert below.json()["parent_id"] == second
    assert parents(client)[child] == second

    assert move(client, child, None).json()["parent_id"] is None
    assert parents(client)[child] is None


def test_subcategories_move_along_to_the_new_parent(
    client: TestClient,
) -> None:
    source = new_category(client, "Quelle")
    child = new_category(client, "Kind", source)
    target = new_category(client, "Ziel")

    assert move(client, source, target).status_code == 200

    now = parents(client)
    assert now[source] == target
    assert now[child] == target


def test_transactions_and_rules_stay_with_the_moved_category(
    client: TestClient,
) -> None:
    run_import(client, statement(RENT, BAKERY), new_account(client))
    source = new_category(client, "Quelle")
    child = new_category(client, "Kind", source)
    target = new_category(client, "Ziel")
    by_hand = transaction_id(client, "Hausverwaltung Muster")
    client.put(
        "/api/transactions/category",
        json={"transaction_ids": [by_hand], "category_id": child},
    )
    new_rule(client, source, contains("counterparty", "Bäckerei"))
    before = {c["id"]: c for c in client.get("/api/categories").json()}
    assignment = category_of(client, "Hausverwaltung Muster")

    assert move(client, source, target).status_code == 200

    after = {c["id"]: c for c in client.get("/api/categories").json()}
    for moved in (source, child):
        for count in ("transaction_count", "rule_count"):
            assert after[moved][count] == before[moved][count]
    assert before[child]["transaction_count"] == 1
    assert before[source]["rule_count"] == 1
    assert category_of(client, "Hausverwaltung Muster") == assignment


@pytest.mark.parametrize("taken", ["Quelle", "kind"])
def test_a_taken_name_refuses_the_whole_move(
    client: TestClient,
    taken: str,
) -> None:
    source = new_category(client, "Quelle")
    child = new_category(client, "Kind", source)
    target = new_category(client, "Ziel")
    new_category(client, taken, target)

    refused = move(client, source, target)

    assert refused.status_code == 409
    assert refused.json()["detail"] == "category_name_taken"
    assert parents(client)[source] is None
    assert parents(client)[child] == source


def test_a_subcategory_named_like_its_parent_refuses_the_move(
    client: TestClient,
) -> None:
    source = new_category(client, "Quelle")
    new_category(client, "Quelle", source)
    target = new_category(client, "Ziel")

    assert move(client, source, target).json()["detail"] == "category_name_taken"


def test_only_a_top_level_category_other_than_itself_is_a_parent(
    client: TestClient,
) -> None:
    source = new_category(client, "Quelle")
    child = new_category(client, "Kind", source)
    rent = category_id(client, "Miete")

    for parent in (source, child, rent):
        refused = move(client, source, parent)
        assert refused.status_code == 409
        assert refused.json()["detail"] == "category_too_deep"
    assert move(client, source, 9999).status_code == 404
    assert move(client, 9999, source).status_code == 404
    assert client.post(f"/api/categories/{source}/move", json={}).status_code == 422


def test_moving_to_the_same_place_changes_nothing(
    client: TestClient,
) -> None:
    source = new_category(client, "Quelle")
    child = new_category(client, "Kind", source)
    before = parents(client)

    assert move(client, child, source).status_code == 200
    assert move(client, source, None).status_code == 200

    assert parents(client) == before
