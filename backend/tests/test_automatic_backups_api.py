"""Automatic backups through the API, and the schedule of the running app."""

import time
from datetime import date
from pathlib import Path

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient

from finance_overview import automatic_backups as auto
from finance_overview import demo
from finance_overview.main import create_app
from finance_overview.storage import profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.schema import upgrade_schema

BASE = "http://127.0.0.1:8000"
PASSPHRASE = "invented passphrase 42"  # noqa: S105 - invented
ROUTE = "/api/backup/automatic"


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    upgrade_schema(engine)
    demo.fill_if_empty(engine, date(2026, 7, 1))
    return engine


@pytest.fixture
def setup(key_store: MemoryKeyStore) -> auto.AutomaticBackups:
    return auto.AutomaticBackups(
        auto.PassphraseVault(key_store, "invented-service"),
        profiles.demo_profile().database.parent,
    )


@pytest.fixture
def client(engine: sa.Engine, setup: auto.AutomaticBackups) -> TestClient:
    app = create_app(database=engine, backups_setup=setup)
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "backups"
    path.mkdir()
    return path


def settings(target: Path, **changes: object) -> dict:
    return {
        "enabled": True,
        "folder": str(target),
        "interval": "daily",
        "keep": 7,
        "passphrase": PASSPHRASE,
    } | changes


def test_automatic_backups_are_off_at_first(client: TestClient) -> None:
    response = client.get(ROUTE)

    assert response.status_code == 200
    assert response.json() == {
        "enabled": False,
        "folder": None,
        "interval": "daily",
        "keep": 7,
        "passphrase_stored": False,
        "last_backup_at": None,
        "last_backup_file": None,
        "current_at": None,
        "last_attempt_at": None,
        "last_problem": None,
        "stale": False,
        "same_filesystem": False,
    }


def test_switching_on_stores_the_passphrase_in_the_keyring_only(
    client: TestClient, folder: Path, key_store: MemoryKeyStore
) -> None:
    response = client.put(ROUTE, json=settings(folder, interval="weekly", keep=3))

    assert response.status_code == 200, response.json()
    view = response.json()
    assert (view["enabled"], view["interval"], view["keep"]) == (True, "weekly", 3)
    assert view["passphrase_stored"] is True
    assert view["stale"] is True
    # The test data lies on the same disk as the folder.
    assert view["same_filesystem"] is True
    assert PASSPHRASE not in response.text
    assert PASSPHRASE not in client.get(ROUTE).text
    assert key_store.passphrases == {"invented-service": PASSPHRASE}


def test_a_backup_can_be_written_at_once(client: TestClient, folder: Path) -> None:
    client.put(ROUTE, json=settings(folder))

    response = client.post(f"{ROUTE}/run")

    assert response.status_code == 200
    view = response.json()
    assert view["last_problem"] is None
    assert view["stale"] is False
    assert [p.name for p in folder.iterdir()] == [view["last_backup_file"]]


def test_a_failed_run_is_reported(client: TestClient, folder: Path) -> None:
    client.put(ROUTE, json=settings(folder))
    folder.rmdir()

    view = client.post(f"{ROUTE}/run").json()

    assert view["last_problem"] == "backup_folder_missing"
    assert view["last_backup_file"] is None


def test_switching_on_without_a_passphrase_is_refused(
    client: TestClient, folder: Path
) -> None:
    body = settings(folder)
    del body["passphrase"]

    response = client.put(ROUTE, json=body)

    assert response.status_code == 409
    assert response.json() == {"detail": "backup_passphrase_required"}
    assert client.get(ROUTE).json()["enabled"] is False


def test_switching_off_removes_the_passphrase(
    client: TestClient, folder: Path, key_store: MemoryKeyStore
) -> None:
    client.put(ROUTE, json=settings(folder))

    response = client.put(ROUTE, json=settings(folder, enabled=False, passphrase=None))

    assert response.json()["passphrase_stored"] is False
    assert key_store.passphrases == {}


@pytest.mark.parametrize(
    ("folder_text", "detail"),
    [
        ("", "backup_folder_required"),
        ("relative", "backup_folder_not_absolute"),
        ("/invented/missing/folder", "backup_folder_missing"),
        (str(profiles.REPOSITORY), "backup_folder_in_repository"),
    ],
)
def test_unusable_folders_are_refused(
    client: TestClient, folder_text: str, detail: str
) -> None:
    response = client.put(ROUTE, json=settings(Path(), folder=folder_text))

    assert response.status_code == 409
    assert response.json() == {"detail": detail}


@pytest.mark.parametrize(
    "changes",
    [
        {"keep": 0},
        {"keep": 101},
        {"interval": "hourly"},
        {"passphrase": "too short"},
        {"passphrase": "invented\npassphrase"},
        {"folder": "/invented\x00folder"},
        {"extra": True},
    ],
)
def test_invalid_settings_are_rejected_without_repeating_them(
    client: TestClient, folder: Path, changes: dict
) -> None:
    response = client.put(ROUTE, json=settings(folder, **changes))

    assert response.status_code == 422
    assert "too short" not in response.text
    assert "invented" not in response.text


def test_unavailable_keyring_is_reported(
    client: TestClient, folder: Path, key_store: MemoryKeyStore
) -> None:
    key_store.unavailable = True

    assert client.get(ROUTE).status_code == 503
    response = client.put(ROUTE, json=settings(folder))
    assert response.status_code == 503
    assert response.json() == {"detail": "keyring_unavailable"}


def test_app_without_the_setup_has_no_automatic_backups(engine: sa.Engine) -> None:
    client = TestClient(create_app(database=engine), base_url=BASE)

    assert client.get(ROUTE).status_code == 404


def test_schedule_needs_a_database_and_the_setup() -> None:
    with pytest.raises(ValueError, match="scheduled backups"):
        create_app(schedule_backups=True)


def test_running_app_writes_a_due_backup_at_its_start(
    engine: sa.Engine, setup: auto.AutomaticBackups, folder: Path
) -> None:
    client = TestClient(
        create_app(database=engine, backups_setup=setup),
        base_url=BASE,
        headers={"Origin": BASE},
    )
    assert client.put(ROUTE, json=settings(folder)).status_code == 200
    app = create_app(database=engine, backups_setup=setup, schedule_backups=True)

    with TestClient(app):
        deadline = time.monotonic() + 30
        while not list(folder.iterdir()) and time.monotonic() < deadline:
            time.sleep(0.1)

    assert len(list(folder.iterdir())) == 1
