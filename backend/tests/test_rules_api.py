"""Categories, rules, precedence, and their effect on transactions."""

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from test_imports_api import (
    BAKERY,
    BOOKS,
    FUEL,
    PENDING,
    RENT,
    SALARY,
    new_account,
    run_import,
    statement,
    undo,
)

from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema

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


@pytest.fixture
def account(client: TestClient) -> int:
    return new_account(client)


@pytest.fixture
def filled(client: TestClient, account: int) -> int:
    run_import(client, statement(RENT, SALARY, BAKERY, BOOKS, FUEL, PENDING), account)
    return account


def category_id(client: TestClient, name: str) -> int:
    categories = client.get("/api/categories").json()
    return next(c["id"] for c in categories if c["name"] == name)


def new_category(client: TestClient, name: str, parent_id: int | None = None) -> int:
    response = client.post(
        "/api/categories", json={"name": name, "parent_id": parent_id}
    )
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def contains(field: str, value: str, operator: str = "contains") -> dict:
    return {"field": field, "operator": operator, "value": value}


def new_rule(
    client: TestClient, category: int, *conditions: dict, **extra: object
) -> int:
    body = {"category_id": category, "conditions": list(conditions)} | extra
    response = client.post("/api/rules", json=body)
    assert response.status_code == 201, response.json()
    return response.json()["id"]


def items(client: TestClient, **filters: object) -> dict[str, dict]:
    response = client.post("/api/transactions/search", json=filters)
    assert response.status_code == 200, response.json()
    return {i["counterparty_name"]: i for i in response.json()["items"]}


def category_of(client: TestClient, name: str) -> dict | None:
    return items(client)[name]["category"]


def transaction_id(client: TestClient, name: str) -> int:
    return items(client)[name]["id"]


# Categories


def test_default_categories_have_two_levels(client: TestClient) -> None:
    categories = client.get("/api/categories").json()
    by_id = {c["id"]: c for c in categories}

    assert len(categories) > 10
    assert any(c["parent_id"] is None for c in categories)
    assert all(
        c["parent_id"] is None or by_id[c["parent_id"]]["parent_id"] is None
        for c in categories
    )
    # Each parent is followed by its children.
    names = [c["name"] for c in categories]
    assert names.index("Wohnen") < names.index("Miete")
    assert (
        names.index("Lebensmittel")
        < names.index("Supermarkt")
        < names.index("Mobilität")
    )


def test_category_can_be_created_renamed_and_moved(client: TestClient) -> None:
    home = category_id(client, "Wohnen")
    created = new_category(client, "Garten")

    renamed = client.patch(f"/api/categories/{created}", json={"name": "Pflanzen"})
    moved = client.patch(f"/api/categories/{created}", json={"parent_id": home})
    top = client.patch(f"/api/categories/{created}", json={"parent_id": None})

    assert renamed.json()["name"] == "Pflanzen"
    assert moved.json()["parent_id"] == home
    assert top.json()["parent_id"] is None


@pytest.mark.parametrize(
    ("name", "parent"),
    [("wohnen", None), ("  WOHNEN ", None), ("miete", "Wohnen")],
)
def test_sibling_names_are_unique_ignoring_case(
    client: TestClient, name: str, parent: str | None
) -> None:
    parent_id = category_id(client, parent) if parent else None

    response = client.post(
        "/api/categories", json={"name": name, "parent_id": parent_id}
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "category_name_taken"}


def test_same_name_may_exist_under_different_parents(client: TestClient) -> None:
    new_category(client, "Sonstiges", category_id(client, "Wohnen"))


def test_only_two_levels_exist(client: TestClient) -> None:
    rent = category_id(client, "Miete")
    home = category_id(client, "Wohnen")
    other = new_category(client, "Eigenes")

    below_child = client.post(
        "/api/categories", json={"name": "Tief", "parent_id": rent}
    )
    parent_under_other = client.patch(
        f"/api/categories/{home}", json={"parent_id": other}
    )
    own_parent = client.patch(f"/api/categories/{other}", json={"parent_id": other})

    assert below_child.json() == {"detail": "category_too_deep"}
    assert parent_under_other.json() == {"detail": "category_too_deep"}
    assert own_parent.json() == {"detail": "category_too_deep"}


@pytest.mark.parametrize("name", ["", "   ", "a\nb", "x" * 101])
def test_invalid_names_are_refused(client: TestClient, name: str) -> None:
    assert client.post("/api/categories", json={"name": name}).status_code == 422


def test_unknown_category_is_not_found(client: TestClient) -> None:
    assert client.patch("/api/categories/9999", json={"name": "x"}).status_code == 404
    assert (
        client.post(
            "/api/categories", json={"name": "x", "parent_id": 9999}
        ).status_code
        == 404
    )


def test_deleting_a_category_requires_a_replacement(client: TestClient) -> None:
    rent = category_id(client, "Miete")

    missing = client.delete(f"/api/categories/{rent}")
    itself = client.delete(f"/api/categories/{rent}", params={"replacement_id": rent})
    unknown = client.delete(f"/api/categories/{rent}", params={"replacement_id": 9999})

    assert missing.status_code == 422
    assert itself.json() == {"detail": "invalid_replacement"}
    assert unknown.json() == {"detail": "invalid_replacement"}
    assert category_id(client, "Miete") == rent


def test_replacement_cannot_be_a_subcategory_that_goes_too(client: TestClient) -> None:
    home = category_id(client, "Wohnen")
    rent = category_id(client, "Miete")

    response = client.delete(f"/api/categories/{home}", params={"replacement_id": rent})

    assert response.status_code == 409


def test_deleting_moves_transactions_and_rules_to_the_replacement(
    client: TestClient, filled: int
) -> None:
    rent, other = category_id(client, "Miete"), category_id(client, "Sonstiges")
    manual = transaction_id(client, "Buchladen Eselsohr")
    client.put(f"/api/transactions/{manual}/category", json={"category_id": rent})
    new_rule(client, rent, contains("counterparty", "hausverwaltung"))

    response = client.delete(
        f"/api/categories/{rent}", params={"replacement_id": other}
    )

    assert response.json() == {"moved_transactions": 2, "moved_rules": 1}
    assert category_of(client, "Hausverwaltung Muster")["category_id"] == other
    manual_after = category_of(client, "Buchladen Eselsohr")
    assert manual_after == {"category_id": other, "source": "manual", "rule_id": None}
    assert client.get("/api/rules").json()[0]["category_id"] == other


def test_deleting_a_parent_deletes_its_subcategories_too(
    client: TestClient, filled: int
) -> None:
    home, rent = category_id(client, "Wohnen"), category_id(client, "Miete")
    other = category_id(client, "Sonstiges")
    client.put(
        f"/api/transactions/{transaction_id(client, 'Buchladen Eselsohr')}/category",
        json={"category_id": rent},
    )

    client.delete(f"/api/categories/{home}", params={"replacement_id": other})

    names = {c["name"] for c in client.get("/api/categories").json()}
    assert "Miete" not in names and "Wohnen" not in names
    assert category_of(client, "Buchladen Eselsohr")["category_id"] == other


# Rules and precedence


def test_rule_categorizes_matching_transactions_only(
    client: TestClient, filled: int
) -> None:
    rent = category_id(client, "Miete")
    rule = new_rule(client, rent, contains("counterparty", "HAUSVERWALTUNG"))

    assert category_of(client, "Hausverwaltung Muster") == {
        "category_id": rent,
        "source": "rule",
        "rule_id": rule,
    }
    assert category_of(client, "Tankstelle Nord") is None


def test_umlauts_and_case_are_compared_as_in_searches(
    client: TestClient, filled: int
) -> None:
    category = category_id(client, "Restaurant und Café")
    new_rule(client, category, contains("counterparty", "BÄCKEREI körnchen", "equals"))

    assert category_of(client, "Bäckerei Körnchen")["category_id"] == category


def test_first_matching_rule_wins_and_order_can_change(
    client: TestClient, filled: int
) -> None:
    first, second = category_id(client, "Tanken"), category_id(client, "Auto")
    rule_a = new_rule(client, first, contains("counterparty", "tankstelle"))
    rule_b = new_rule(client, second, contains("purpose", "e"))
    assert category_of(client, "Tankstelle Nord")["category_id"] == first

    response = client.put("/api/rules/order", json={"rule_ids": [rule_b, rule_a]})

    assert [r["id"] for r in response.json()] == [rule_b, rule_a]
    after = category_of(client, "Tankstelle Nord")
    assert after["category_id"] == second
    assert after["rule_id"] == rule_b


def test_order_must_name_every_rule_once(client: TestClient) -> None:
    category = category_id(client, "Auto")
    rule = new_rule(client, category, contains("counterparty", "a"))

    for ids in ([], [rule, rule], [rule, 9999]):
        response = client.put("/api/rules/order", json={"rule_ids": ids})
        assert response.json() == {"detail": "invalid_order"}


def test_manual_assignment_beats_rules_and_survives_every_change(
    client: TestClient, filled: int
) -> None:
    rent, fuel = category_id(client, "Miete"), category_id(client, "Tanken")
    target = transaction_id(client, "Tankstelle Nord")
    rule = new_rule(client, fuel, contains("counterparty", "tankstelle"))
    client.put(f"/api/transactions/{target}/category", json={"category_id": rent})
    manual = {"category_id": rent, "source": "manual", "rule_id": None}
    assert category_of(client, "Tankstelle Nord") == manual

    client.patch(f"/api/rules/{rule}", json={"enabled": False})
    client.patch(f"/api/rules/{rule}", json={"enabled": True})
    client.patch(
        f"/api/rules/{rule}", json={"category_id": category_id(client, "Auto")}
    )
    other = new_rule(client, fuel, contains("counterparty", "tankstelle"))
    client.put("/api/rules/order", json={"rule_ids": [other, rule]})
    client.delete(f"/api/rules/{rule}")
    run_import(client, statement(BAKERY, entry_again()), 1)

    assert category_of(client, "Tankstelle Nord") == manual


def entry_again() -> str:
    from camt_documents import entry

    return entry("5.00", day=9, name="Neue Tankstelle Nord")


def test_changing_disabling_and_deleting_a_rule_update_automatic_assignments(
    client: TestClient, filled: int
) -> None:
    rent, fuel = category_id(client, "Miete"), category_id(client, "Tanken")
    rule = new_rule(client, rent, contains("counterparty", "tankstelle"))
    assert category_of(client, "Tankstelle Nord")["category_id"] == rent

    client.patch(f"/api/rules/{rule}", json={"category_id": fuel})
    assert category_of(client, "Tankstelle Nord")["category_id"] == fuel

    client.patch(
        f"/api/rules/{rule}", json={"conditions": [contains("counterparty", "buch")]}
    )
    assert category_of(client, "Tankstelle Nord") is None
    assert category_of(client, "Buchladen Eselsohr")["category_id"] == fuel

    client.patch(f"/api/rules/{rule}", json={"enabled": False})
    assert category_of(client, "Buchladen Eselsohr") is None

    client.patch(f"/api/rules/{rule}", json={"enabled": True})
    assert category_of(client, "Buchladen Eselsohr") is not None
    client.delete(f"/api/rules/{rule}")
    assert category_of(client, "Buchladen Eselsohr") is None


def test_deleting_a_rule_hands_its_transactions_to_the_next_match(
    client: TestClient, filled: int
) -> None:
    first, second = category_id(client, "Tanken"), category_id(client, "Auto")
    rule_a = new_rule(client, first, contains("counterparty", "tankstelle"))
    rule_b = new_rule(client, second, {"field": "direction", "direction": "expense"})

    client.delete(f"/api/rules/{rule_a}")

    assert category_of(client, "Tankstelle Nord") == {
        "category_id": second,
        "source": "rule",
        "rule_id": rule_b,
    }
    assert [r["id"] for r in client.get("/api/rules").json()] == [rule_b]


def test_applying_rules_again_changes_nothing(
    client: TestClient, engine: sa.Engine, filled: int
) -> None:
    new_rule(
        client,
        category_id(client, "Auto"),
        {"field": "direction", "direction": "expense"},
    )
    before = items(client)

    rule = client.get("/api/rules").json()[0]
    client.patch(f"/api/rules/{rule['id']}", json={})

    assert items(client) == before


def test_new_imports_are_categorized_when_confirmed(
    client: TestClient, account: int
) -> None:
    category = category_id(client, "Tanken")
    new_rule(client, category, contains("counterparty", "tankstelle"))

    run_import(client, statement(FUEL, BOOKS), account)

    assert category_of(client, "Tankstelle Nord")["category_id"] == category
    assert category_of(client, "Buchladen Eselsohr") is None


def test_rules_cover_all_condition_kinds(client: TestClient, filled: int) -> None:
    category = category_id(client, "Sonstiges")
    new_rule(
        client,
        category,
        {"field": "amount", "currency": "EUR", "min_amount": "50", "max_amount": "100"},
        {"field": "direction", "direction": "expense"},
        {"field": "account", "account_id": filled},
    )

    assert category_of(client, "Tankstelle Nord")["category_id"] == category
    assert category_of(client, "Hausverwaltung Muster") is None
    assert category_of(client, "Beispiel AG") is None

    other_account = new_account(client, "Second invented account")
    elsewhere = new_rule(
        client, category, {"field": "account", "account_id": other_account}
    )
    assert client.get("/api/rules").json()[-1]["id"] == elsewhere
    assert len([i for i in items(client).values() if i["category"]]) == 1


def test_pending_transactions_are_categorized_too(
    client: TestClient, filled: int
) -> None:
    category = category_id(client, "Restaurant und Café")

    new_rule(client, category, contains("counterparty", "café"))

    assert category_of(client, "Café Müßiggang")["category_id"] == category


@pytest.mark.parametrize(
    "body",
    [
        {"category_id": 9999, "conditions": [contains("counterparty", "a")]},
        {"category_id": 1, "conditions": []},
        {"category_id": 1, "conditions": [contains("counterparty", "a", "regex")]},
        {"category_id": 1, "conditions": [{"field": "account", "account_id": 9999}]},
        {"category_id": 1, "conditions": [contains("counterparty", "a")], "x": 1},
    ],
)
def test_invalid_rules_are_refused_and_change_nothing(
    client: TestClient, filled: int, body: dict
) -> None:
    assert client.post("/api/rules", json=body).status_code in (404, 422)
    assert client.get("/api/rules").json() == []


def test_unknown_rule_is_not_found(client: TestClient) -> None:
    assert client.patch("/api/rules/9999", json={}).status_code == 404
    assert client.delete("/api/rules/9999").status_code == 404


# Preview


def preview(
    client: TestClient, category: int, *conditions: dict, **extra: object
) -> dict:
    body = {"category_id": category, "conditions": list(conditions)} | extra
    response = client.post("/api/rules/preview", json=body)
    assert response.status_code == 200, response.json()
    return response.json()


def test_preview_shows_affected_transactions_and_stores_nothing(
    client: TestClient, filled: int
) -> None:
    category = category_id(client, "Tanken")

    result = preview(client, category, contains("counterparty", "tankstelle"))

    assert result["matching_count"] == 1
    assert result["manual_count"] == 0
    assert result["changed_count"] == 1
    assert [i["transaction"]["counterparty_name"] for i in result["items"]] == [
        "Tankstelle Nord"
    ]
    assert result["items"][0]["new_category_id"] == category
    assert result["items"][0]["transaction"]["category"] is None
    assert client.get("/api/rules").json() == []
    assert category_of(client, "Tankstelle Nord") is None


def test_preview_counts_manual_decisions_as_unaffected(
    client: TestClient, filled: int
) -> None:
    rent, fuel = category_id(client, "Miete"), category_id(client, "Tanken")
    client.put(
        f"/api/transactions/{transaction_id(client, 'Tankstelle Nord')}/category",
        json={"category_id": rent},
    )

    result = preview(client, fuel, contains("counterparty", "tankstelle"))

    assert (result["matching_count"], result["manual_count"]) == (1, 1)
    assert result["changed_count"] == 0 and result["items"] == []


def test_preview_of_an_edit_shows_what_would_be_lost(
    client: TestClient, filled: int
) -> None:
    fuel = category_id(client, "Tanken")
    rule = new_rule(client, fuel, contains("counterparty", "tankstelle"))

    result = preview(client, fuel, contains("counterparty", "buch"), rule_id=rule)

    changed = {
        i["transaction"]["counterparty_name"]: i["new_category_id"]
        for i in result["items"]
    }
    assert changed == {"Tankstelle Nord": None, "Buchladen Eselsohr": fuel}
    assert category_of(client, "Tankstelle Nord")["category_id"] == fuel


def test_preview_of_a_new_rule_respects_earlier_rules(
    client: TestClient, filled: int
) -> None:
    fuel, auto = category_id(client, "Tanken"), category_id(client, "Auto")
    new_rule(client, fuel, contains("counterparty", "tankstelle"))

    result = preview(client, auto, contains("counterparty", "tankstelle"))

    assert result["matching_count"] == 1
    assert result["changed_count"] == 0


def test_preview_with_unknown_rule_is_not_found(client: TestClient) -> None:
    body = {
        "category_id": category_id(client, "Auto"),
        "conditions": [contains("counterparty", "a")],
        "rule_id": 9999,
    }

    assert client.post("/api/rules/preview", json=body).status_code == 404


# Manual assignment, bulk, and search


def test_bulk_assignment_and_return_to_automatic(
    client: TestClient, filled: int
) -> None:
    category, fuel = category_id(client, "Sonstiges"), category_id(client, "Tanken")
    ids = [transaction_id(client, n) for n in ("Buchladen Eselsohr", "Tankstelle Nord")]
    new_rule(client, fuel, contains("counterparty", "tankstelle"))

    response = client.put(
        "/api/transactions/category",
        json={"transaction_ids": ids, "category_id": category},
    )
    assert response.json() == {"changed": 2}
    assert {
        category_of(client, n)["source"]
        for n in ("Buchladen Eselsohr", "Tankstelle Nord")
    } == {"manual"}

    client.put(
        "/api/transactions/category", json={"transaction_ids": ids, "category_id": None}
    )

    assert category_of(client, "Buchladen Eselsohr") is None
    assert category_of(client, "Tankstelle Nord")["source"] == "rule"


def test_bulk_assignment_is_all_or_nothing(client: TestClient, filled: int) -> None:
    ids = [transaction_id(client, "Buchladen Eselsohr"), 9999]

    response = client.put(
        "/api/transactions/category",
        json={"transaction_ids": ids, "category_id": category_id(client, "Auto")},
    )

    assert response.status_code == 404
    assert category_of(client, "Buchladen Eselsohr") is None


def test_unknown_category_cannot_be_assigned(client: TestClient, filled: int) -> None:
    target = transaction_id(client, "Buchladen Eselsohr")

    response = client.put(
        f"/api/transactions/{target}/category", json={"category_id": 9999}
    )

    assert response.json() == {"detail": "category_not_found"}


def test_detail_shows_the_category_and_its_reason(
    client: TestClient, filled: int
) -> None:
    fuel = category_id(client, "Tanken")
    rule = new_rule(client, fuel, contains("counterparty", "tankstelle"))

    detail = client.get(
        f"/api/transactions/{transaction_id(client, 'Tankstelle Nord')}"
    )

    assert detail.json()["category"] == {
        "category_id": fuel,
        "source": "rule",
        "rule_id": rule,
    }


def test_search_by_category_includes_subcategories_and_finds_the_inbox(
    client: TestClient, filled: int
) -> None:
    home, rent = category_id(client, "Wohnen"), category_id(client, "Miete")
    new_rule(client, rent, contains("counterparty", "hausverwaltung"))
    client.put(
        f"/api/transactions/{transaction_id(client, 'Buchladen Eselsohr')}/category",
        json={"category_id": home},
    )

    assert set(items(client, category_id=home)) == {
        "Hausverwaltung Muster",
        "Buchladen Eselsohr",
    }
    assert set(items(client, category_id=rent)) == {"Hausverwaltung Muster"}
    inbox = items(client, uncategorized=True)
    assert "Hausverwaltung Muster" not in inbox
    assert len(inbox) == 4


def test_search_rejects_category_and_inbox_together(client: TestClient) -> None:
    response = client.post(
        "/api/transactions/search", json={"category_id": 1, "uncategorized": True}
    )

    assert response.status_code == 422


def test_manual_assignment_makes_undo_ask_first(
    client: TestClient, account: int
) -> None:
    imported = run_import(client, statement(BOOKS), account)
    target = transaction_id(client, "Buchladen Eselsohr")
    client.put(
        f"/api/transactions/{target}/category",
        json={"category_id": category_id(client, "Auto")},
    )

    refused = undo(client, imported["id"])
    forced = undo(client, imported["id"], discard_manual_changes=True)

    assert refused.status_code == 409
    assert forced.status_code == 204
    assert items(client) == {}


def test_undo_removes_the_assignments_of_removed_transactions(
    client: TestClient, engine: sa.Engine, account: int
) -> None:
    new_rule(client, category_id(client, "Auto"), contains("counterparty", "buch"))
    imported = run_import(client, statement(BOOKS), account)

    undo(client, imported["id"])

    with engine.connect() as connection:
        count = connection.execute(sa.text("SELECT count(*) FROM category_assignments"))
        assert count.scalar_one() == 0


def test_category_and_rule_counts_are_listed(client: TestClient, filled: int) -> None:
    fuel = category_id(client, "Tanken")
    new_rule(client, fuel, contains("counterparty", "tankstelle"))

    listed = {c["name"]: c for c in client.get("/api/categories").json()}

    assert (listed["Tanken"]["transaction_count"], listed["Tanken"]["rule_count"]) == (
        1,
        1,
    )
    assert listed["Auto"]["transaction_count"] == 0
