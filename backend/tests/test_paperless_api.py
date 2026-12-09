import logging
from collections.abc import Iterator

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fake_paperless import TOKEN, FakePaperless, document_page, running
from fastapi.testclient import TestClient

from finance_overview import paperless_client
from finance_overview.main import create_app
from finance_overview.paperless import TokenVault
from finance_overview.storage import profiles, schema
from finance_overview.storage.database import open_database
from finance_overview.storage.errors import KeyringUnavailable
from finance_overview.storage.models import Setting

BASE = "http://127.0.0.1:8000"
SERVICE = profiles.demo_profile().key_service


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    schema.upgrade_schema(engine)
    return engine


@pytest.fixture
def client(engine: sa.Engine, key_store: MemoryKeyStore) -> TestClient:
    app = create_app(database=engine, tokens=TokenVault(key_store, SERVICE))
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


@pytest.fixture
def paperless() -> Iterator[FakePaperless]:
    with running() as fake:
        yield fake


@pytest.fixture
def requests_made(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """Records every connection to Paperless; there must be none."""
    made: list[object] = []
    real = paperless_client.connect

    def recording(address: paperless_client.Address) -> object:
        made.append(address)
        return real(address)

    monkeypatch.setattr(paperless_client, "connect", recording)
    return made


def save(client: TestClient, **changes: object) -> dict:
    response = client.put("/api/paperless", json={"enabled": True, **changes})
    assert response.status_code == 200, response.json()
    return response.json()


def test_the_connection_is_off_by_default(client: TestClient) -> None:
    assert client.get("/api/paperless").json() == {
        "enabled": False,
        "base_url": None,
        "remote": False,
        "token_stored": False,
    }


def test_settings_are_saved_and_the_token_only_in_the_keyring(
    client: TestClient, engine: sa.Engine, key_store: MemoryKeyStore
) -> None:
    result = save(client, base_url="http://localhost:8010/", token=TOKEN)

    assert result == {
        "enabled": True,
        "base_url": "http://localhost:8010",
        "remote": False,
        "token_stored": True,
    }
    assert key_store.tokens == {SERVICE: TOKEN}
    with engine.connect() as connection:
        stored = connection.execute(sa.select(Setting.key, Setting.value)).all()
    assert all(TOKEN not in value for _, value in stored)
    assert TOKEN not in client.get("/api/paperless").text


def test_saving_without_a_token_keeps_the_stored_one(
    client: TestClient, key_store: MemoryKeyStore
) -> None:
    save(client, base_url="http://localhost:8010", token=TOKEN)

    result = save(client, enabled=False, base_url="http://localhost:8010")

    assert result["enabled"] is False
    assert key_store.tokens == {SERVICE: TOKEN}


def test_a_new_address_forgets_the_token_of_the_old_one(
    client: TestClient, key_store: MemoryKeyStore
) -> None:
    save(client, base_url="http://localhost:8010", token=TOKEN)

    result = save(client, base_url="http://localhost:8011")

    assert result["token_stored"] is False
    assert key_store.tokens == {}


def test_the_token_can_be_removed(
    client: TestClient, key_store: MemoryKeyStore
) -> None:
    save(client, base_url="http://localhost:8010", token=TOKEN)

    assert client.delete("/api/paperless/token").status_code == 204
    assert client.delete("/api/paperless/token").status_code == 204
    assert key_store.tokens == {}
    assert client.get("/api/paperless").json()["token_stored"] is False


def test_enabling_needs_an_address(client: TestClient) -> None:
    response = client.put("/api/paperless", json={"enabled": True, "base_url": " "})

    assert response.status_code == 422
    assert response.json() == {"detail": "paperless_url_required"}


def test_disabled_without_an_address_is_fine(client: TestClient) -> None:
    result = save(client, enabled=False, base_url=None)

    assert result["base_url"] is None


def test_a_remote_address_needs_a_confirmation(client: TestClient) -> None:
    response = client.put(
        "/api/paperless",
        json={"enabled": True, "base_url": "https://paperless.invalid"},
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "remote_not_confirmed"}
    assert client.get("/api/paperless").json()["base_url"] is None

    result = save(client, base_url="https://paperless.invalid", confirm_remote=True)
    assert result["remote"] is True


@pytest.mark.parametrize("enabled", [True, False])
def test_plain_http_to_a_remote_address_is_refused(
    client: TestClient, enabled: bool
) -> None:
    response = client.put(
        "/api/paperless",
        json={
            "enabled": enabled,
            "base_url": "http://192.0.2.10:8000",
            "confirm_remote": True,
        },
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "insecure_paperless_url"}


def test_an_invalid_address_is_refused(client: TestClient) -> None:
    response = client.put(
        "/api/paperless",
        json={"enabled": True, "base_url": "http://user:secret@localhost"},
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "invalid_paperless_url"}
    assert "secret" not in response.text


@pytest.mark.parametrize("token", ["", "with space", "line\nbreak", "x" * 257])
def test_unusable_tokens_are_refused_without_echo(
    client: TestClient, key_store: MemoryKeyStore, token: str
) -> None:
    response = client.put(
        "/api/paperless",
        json={"enabled": True, "base_url": "http://localhost:8010", "token": token},
    )

    assert response.status_code == 422
    assert key_store.tokens == {}
    if token:
        assert token not in response.text


def test_the_test_reports_version_and_document_count(
    client: TestClient, paperless: FakePaperless
) -> None:
    paperless.answer.body = document_page(count=7)
    save(client, base_url=paperless.url, token=TOKEN)

    response = client.post("/api/paperless/test")

    assert response.status_code == 200
    assert response.json() == {"version": "2.99.0", "document_count": 7}
    assert TOKEN not in response.text


def test_no_request_while_disabled(
    client: TestClient, paperless: FakePaperless, requests_made: list[object]
) -> None:
    save(client, enabled=False, base_url=paperless.url, token=TOKEN)

    response = client.post("/api/paperless/test")

    assert response.status_code == 409
    assert response.json() == {"detail": "paperless_disabled"}
    assert requests_made == []
    assert paperless.requests == []


def test_no_request_without_a_token(
    client: TestClient, paperless: FakePaperless, requests_made: list[object]
) -> None:
    save(client, base_url=paperless.url)

    response = client.post("/api/paperless/test")

    assert response.status_code == 409
    assert response.json() == {"detail": "paperless_token_missing"}
    assert requests_made == []


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"status": 401}, "paperless_token_rejected"),
        ({"status": 406}, "paperless_unsupported_version"),
        ({"status": 302}, "paperless_redirect"),
        ({"body": b"{"}, "paperless_invalid_response"),
        ({"body": b" " * (2 * 1024 * 1024)}, "paperless_response_too_large"),
    ],
)
def test_failures_of_the_instance_are_clear_errors(
    client: TestClient,
    paperless: FakePaperless,
    caplog: pytest.LogCaptureFixture,
    change: dict,
    code: str,
) -> None:
    for name, value in change.items():
        setattr(paperless.answer, name, value)
    save(client, base_url=paperless.url, token=TOKEN)

    with caplog.at_level(logging.DEBUG):
        response = client.post("/api/paperless/test")

    assert response.status_code == 502
    assert response.json() == {"detail": code}
    assert TOKEN not in response.text
    assert TOKEN not in caplog.text
    assert paperless.url not in caplog.text


def test_an_unreachable_instance_leaves_the_app_working(client: TestClient) -> None:
    with running() as fake:
        url = fake.url
    save(client, base_url=url, token=TOKEN)

    response = client.post("/api/paperless/test")

    assert response.status_code == 502
    assert response.json() == {"detail": "paperless_unreachable"}
    assert client.get("/api/accounts").status_code == 200
    assert client.get("/api/paperless").status_code == 200


def test_an_unavailable_keyring_is_a_clear_error(
    client: TestClient, key_store: MemoryKeyStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(service: str) -> None:
        raise KeyringUnavailable

    monkeypatch.setattr(key_store, "read_token", unavailable)

    response = client.get("/api/paperless")

    assert response.status_code == 503
    assert response.json() == {"detail": "keyring_unavailable"}


def test_changes_need_the_matching_origin(client: TestClient) -> None:
    response = client.put(
        "/api/paperless",
        json={"enabled": True, "base_url": "http://localhost:8010"},
        headers={"Origin": "http://evil.invalid"},
    )

    assert response.status_code == 403


def test_without_a_keyring_entry_the_routes_are_absent(engine: sa.Engine) -> None:
    client = TestClient(create_app(database=engine), base_url=BASE)

    assert client.get("/api/paperless").status_code == 404
