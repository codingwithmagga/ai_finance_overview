"""Category suggestions from file to answer, with a stand-in for the model."""

import logging
from collections.abc import Iterator

import pytest
import sqlalchemy as sa
from camt_documents import entry
from conftest import MemoryKeyStore
from fake_local_model import MODEL, FakeModel, running
from fastapi.testclient import TestClient
from test_imports_api import new_account, run_import, statement
from test_rules_api import category_id, contains, items, new_category, new_rule

from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
URL = "/api/category-suggestions"
VET = entry("45.17", day=1, name="Tierpraxis Muster", reference="S-1")
VET_AGAIN = entry("46.17", day=2, name="Tierpraxis Muster", reference="S-2")
SHOES = entry("80.00", day=3, name="Schuhhaus Muster", reference="S-3")
RIDDLE = entry("7.00", day=4, name="XQ Beispiel", reference="S-4")
PENDING = entry("9.00", day=5, name="Vorgemerkt Muster", pending=True)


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
def model(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeModel]:
    with running(monkeypatch) as fake:
        fake.labels = {"Tierpraxis": "Tiere", "Schuhhaus": "Kleidung"}
        yield fake


@pytest.fixture
def filled(client: TestClient) -> int:
    account = new_account(client)
    run_import(client, statement(VET, VET_AGAIN, SHOES, RIDDLE, PENDING), account)
    return account


def switch(client: TestClient, enabled: bool = True, name: str = MODEL) -> None:
    response = client.put("/api/local-model", json={"enabled": enabled, "model": name})
    assert response.status_code == 200, response.json()


def wait(client: TestClient) -> dict:
    client.app.state.suggestion_runner.wait(10)
    return client.get(URL).json()


def run(client: TestClient) -> dict:
    response = client.post(f"{URL}/run")
    assert response.status_code == 200, response.json()
    return wait(client)


def names(view: dict) -> list[str]:
    return [item["examples"][0]["counterparty_name"] for item in view["items"]]


def test_is_off_by_default_and_asks_nothing(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    assert client.get("/api/local-model").json() == {"enabled": False, "model": MODEL}

    response = client.post(f"{URL}/run")

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "local_model_disabled",
    )
    assert model.questions == []
    assert client.get(URL).json()["enabled"] is False


def test_suggests_once_per_payee_and_assigns_nothing(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    switch(client)
    assert client.get(URL).json()["open_count"] == 3

    view = run(client)

    assert names(view) == ["Tierpraxis Muster", "Schuhhaus Muster"]
    assert view["items"][0]["category_id"] == category_id(client, "Tiere")
    assert len(view["items"][0]["transaction_ids"]) == 2
    assert (view["state"], view["done"], view["total"]) == ("idle", 3, 3)
    assert (view["open_count"], view["unknown_count"]) == (0, 1)
    assert view["problem"] is None
    assert all(item["category"] is None for item in items(client).values())


def test_the_model_learns_no_amounts_dates_or_pending_entries(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    switch(client)
    run(client)

    assert "Tierpraxis Muster" in model.asked
    for private in ("45", "46", "17", "2026", "Vorgemerkt", "DE"):
        assert private not in model.asked


def test_a_confirmed_suggestion_is_a_decision_by_hand(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    switch(client)
    suggestion = run(client)["items"][0]

    response = client.put(
        "/api/transactions/category",
        json={
            "transaction_ids": suggestion["transaction_ids"],
            "category_id": suggestion["category_id"],
        },
    )

    assert response.json() == {"changed": 2}
    assert items(client)["Tierpraxis Muster"]["category"]["source"] == "manual"
    assert names(client.get(URL).json()) == ["Schuhhaus Muster"]


def test_a_rule_made_meanwhile_removes_the_suggestion(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    switch(client)
    run(client)

    new_rule(
        client, category_id(client, "Kleidung"), contains("counterparty", "Schuhhaus")
    )

    assert names(client.get(URL).json()) == ["Tierpraxis Muster"]


def test_a_rejected_suggestion_is_not_asked_again(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    switch(client)
    first = run(client)["items"][0]["id"]

    view = client.post(f"{URL}/{first}/reject").json()
    assert names(view) == ["Schuhhaus Muster"]

    asked = len(model.questions)
    assert names(run(client)) == ["Schuhhaus Muster"]
    assert len(model.questions) == asked
    assert client.post(f"{URL}/999/reject").status_code == 404


def test_new_categories_are_a_reason_to_ask_again(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    switch(client)
    first = run(client)["items"][0]["id"]
    client.post(f"{URL}/{first}/reject")
    new_category(client, "Rätsel")
    model.labels["XQ"] = "Rätsel"

    view = run(client)

    assert len(view["items"]) == 3
    assert view["unknown_count"] == 0


def test_a_deleted_category_is_not_suggested(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    switch(client)
    run(client)
    gone, target = category_id(client, "Kleidung"), category_id(client, "Tiere")
    client.delete(f"/api/categories/{gone}?replacement_id={target}")

    assert names(client.get(URL).json()) == ["Tierpraxis Muster"]


def test_cancelling_keeps_what_was_answered(
    client: TestClient,
    filled: int,
    model: FakeModel,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "finance_overview.category_suggestions.LOCAL_MODEL_BATCH_SIZE", 1
    )
    switch(client)
    model.release.clear()
    assert client.post(f"{URL}/run").json()["state"] == "running"
    # A second start goes on with the same run.
    assert client.post(f"{URL}/run").json()["total"] == 3

    assert client.delete(f"{URL}/run").json()["state"] == "cancelling"
    model.release.set()
    view = wait(client)

    assert view["state"] == "idle"
    assert view["done"] <= 1
    assert view["open_count"] >= 2


def test_switching_off_stops_the_run_and_hides_suggestions(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    switch(client)
    model.release.clear()
    client.post(f"{URL}/run")

    switch(client, enabled=False)

    assert client.get(URL).json()["state"] == "cancelling"
    model.release.set()
    view = wait(client)
    assert (view["state"], view["items"]) == ("idle", [])


def test_a_missing_model_is_reported_at_once(
    client: TestClient, filled: int, model: FakeModel
) -> None:
    model.models = []
    switch(client)

    response = client.post(f"{URL}/run")

    assert (response.status_code, response.json()["detail"]) == (
        502,
        "local_model_not_installed",
    )
    assert client.get(URL).json()["state"] == "idle"


def test_a_failure_during_the_run_is_reported_without_private_text(
    client: TestClient,
    filled: int,
    model: FakeModel,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    switch(client)
    model.answers["/api/chat"] = (200, b'{"message": {"content": "Tierpraxis"}}')

    view = run(client)

    assert (view["state"], view["problem"]) == ("idle", "local_model_invalid_response")
    assert view["open_count"] == 3
    assert "Tierpraxis" not in caplog.text


def test_an_unforeseen_error_ends_the_run_and_logs_its_kind_only(
    client: TestClient,
    filled: int,
    model: FakeModel,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def fail(*_: object) -> None:
        raise RuntimeError("Tierpraxis Muster")

    monkeypatch.setattr(
        "finance_overview.category_suggestions.local_model_client.choose", fail
    )
    switch(client)

    view = run(client)

    assert (view["state"], view["problem"]) == ("idle", "local_model_failed")
    assert "RuntimeError" in caplog.text
    assert "Tierpraxis" not in caplog.text


@pytest.mark.parametrize("name", ["", "a b", "../x", "x" * 101, "-x"])
def test_refuses_an_invalid_model_name(client: TestClient, name: str) -> None:
    response = client.put("/api/local-model", json={"enabled": True, "model": name})

    assert response.status_code == 422


def test_refuses_a_cloud_model(client: TestClient) -> None:
    response = client.put(
        "/api/local-model", json={"enabled": True, "model": "big:cloud"}
    )

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "local_model_not_local",
    )
