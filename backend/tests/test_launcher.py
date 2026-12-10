from pathlib import Path
from typing import Any

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi import FastAPI
from fastapi.testclient import TestClient

from finance_overview import __main__ as launcher
from finance_overview import dev
from finance_overview.storage import profiles
from finance_overview.storage.backup import create_backup
from finance_overview.storage.database import claim, open_database
from finance_overview.storage.errors import AppRunning
from finance_overview.storage.schema import upgrade_schema

PASSPHRASE = "invented passphrase"  # noqa: S105 - invented


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(launcher.uvicorn, "run", lambda app, **kw: calls.append(kw))
    monkeypatch.delenv(launcher.PORT_VARIABLE, raising=False)
    return calls


@pytest.fixture
def built_frontend(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "index.html").write_text("<!doctype html>")
    monkeypatch.setattr(launcher, "FRONTEND_DIR", tmp_path)
    return tmp_path


@pytest.mark.usefixtures("built_frontend")
def test_listens_on_loopback_only(
    started: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOST", "0.0.0.0")  # noqa: S104 - must have no effect
    monkeypatch.setenv("UVICORN_HOST", "0.0.0.0")  # noqa: S104

    launcher.main([])

    assert started == [
        {"host": "127.0.0.1", "port": launcher.DEFAULT_PORT, "access_log": False}
    ]


@pytest.mark.usefixtures("built_frontend")
def test_port_is_configurable(
    started: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(launcher.PORT_VARIABLE, "8123")

    launcher.main([])

    assert started[0]["port"] == 8123


@pytest.mark.usefixtures("built_frontend")
@pytest.mark.parametrize("value", ["", "abc", "0", "65536"])
def test_invalid_port_stops_the_start(
    started: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv(launcher.PORT_VARIABLE, value)

    with pytest.raises(SystemExit, match=launcher.PORT_VARIABLE):
        launcher.main([])
    assert started == []


def test_missing_build_explains_what_to_do(
    started: list[dict[str, Any]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(launcher, "FRONTEND_DIR", tmp_path / "missing")

    with pytest.raises(SystemExit, match="npm run build"):
        launcher.main([])
    assert started == []


@pytest.mark.usefixtures("built_frontend")
def test_start_creates_the_real_database(
    started: list[dict[str, Any]], key_store: MemoryKeyStore
) -> None:
    launcher.main([])

    assert profiles.real_profile().database.is_file()
    assert not profiles.demo_profile().database.exists()
    assert list(key_store.entries) == [profiles.real_profile().key_service]


@pytest.mark.usefixtures("built_frontend")
def test_demo_mode_never_touches_real_data(
    started: list[dict[str, Any]], key_store: MemoryKeyStore
) -> None:
    launcher.main(["--demo"])

    assert started[0]["port"] == launcher.DEMO_PORT != launcher.DEFAULT_PORT
    assert profiles.demo_profile().database.is_file()
    assert not profiles.real_profile().database.parent.exists()
    assert set(key_store.reads) == {profiles.demo_profile().key_service}


@pytest.mark.usefixtures("built_frontend")
def test_missing_key_stops_the_start(
    started: list[dict[str, Any]], key_store: MemoryKeyStore
) -> None:
    launcher.main([])
    key_store.entries.clear()
    started.clear()

    with pytest.raises(SystemExit, match="Schlüssel"):
        launcher.main([])
    assert started == []


def test_missing_build_creates_no_key(
    started: list[dict[str, Any]],
    key_store: MemoryKeyStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(launcher, "FRONTEND_DIR", tmp_path / "missing")

    with pytest.raises(SystemExit):
        launcher.main([])
    assert key_store.entries == {}


def account_names(app: FastAPI) -> list[str]:
    client = TestClient(app, base_url="http://127.0.0.1:8000")
    return [account["name"] for account in client.get("/api/accounts").json()]


@pytest.fixture
def served(monkeypatch: pytest.MonkeyPatch) -> list[FastAPI]:
    apps: list[FastAPI] = []
    monkeypatch.setattr(launcher.uvicorn, "run", lambda app, **kw: apps.append(app))
    # The tests address the app on the default port.
    monkeypatch.setattr(launcher, "DEMO_PORT", launcher.DEFAULT_PORT)
    monkeypatch.delenv(launcher.PORT_VARIABLE, raising=False)
    return apps


@pytest.mark.usefixtures("built_frontend")
def test_real_data_starts_without_accounts(served: list[FastAPI]) -> None:
    launcher.main([])

    assert account_names(served[0]) == []


@pytest.mark.usefixtures("built_frontend")
def test_demo_mode_offers_demo_accounts_once(served: list[FastAPI]) -> None:
    launcher.main(["--demo"])
    launcher.main(["--demo"])

    names = account_names(served[1])
    assert len(names) > 1
    assert names == account_names(served[0])


@pytest.mark.usefixtures("built_frontend")
def test_database_of_a_newer_version_stops_the_start(
    served: list[FastAPI], key_store: MemoryKeyStore
) -> None:
    launcher.main([])
    engine = open_database(profiles.real_profile(), key_store)
    with engine.begin() as connection:
        connection.execute(sa.text("UPDATE alembic_version SET version_num = '9999'"))
    engine.dispose()
    served.clear()

    with pytest.raises(SystemExit, match="neueren Version"):
        launcher.main([])
    assert served == []


def test_development_server_uses_demo_data_only(key_store: MemoryKeyStore) -> None:
    assert account_names(dev.create_app())

    assert not profiles.real_profile().database.parent.exists()
    assert set(key_store.reads) == {profiles.demo_profile().key_service}


@pytest.mark.usefixtures("built_frontend")
def test_second_start_with_the_same_data_is_refused(
    started: list[dict[str, Any]],
) -> None:
    with claim(profiles.real_profile()), pytest.raises(SystemExit, match="läuft"):
        launcher.main([])
    assert started == []


@pytest.fixture
def real_backup(tmp_path: Path, key_store: MemoryKeyStore) -> Path:
    engine = open_database(profiles.real_profile(), key_store)
    upgrade_schema(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO accounts (name, type) VALUES ('Invented', 'checking')"
        )
    path = tmp_path / "invented.backup"
    path.write_bytes(create_backup(engine, PASSPHRASE))
    engine.dispose()
    return path


def typed_passphrase(monkeypatch: pytest.MonkeyPatch, passphrase: str) -> None:
    monkeypatch.setattr(launcher.getpass, "getpass", lambda prompt: passphrase)


def test_restore_on_a_new_computer(
    real_backup: Path,
    started: list[dict[str, Any]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "other-computer"))
    store = MemoryKeyStore()
    monkeypatch.setattr(launcher.keys, "SystemKeyStore", lambda: store)
    typed_passphrase(monkeypatch, PASSPHRASE)

    launcher.main(["--restore", str(real_backup)])

    assert started == []
    assert "wiederhergestellt" in capsys.readouterr().out
    engine = open_database(profiles.real_profile(), store)
    with engine.connect() as connection:
        names = connection.exec_driver_sql("SELECT name FROM accounts").scalars()
        assert names.all() == ["Invented"]


def test_restore_with_a_wrong_passphrase_explains_and_changes_nothing(
    real_backup: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = profiles.real_profile().database
    before = database.read_bytes()
    typed_passphrase(monkeypatch, "wrong")

    with pytest.raises(SystemExit, match="Passphrase"):
        launcher.main(["--restore", str(real_backup)])
    assert database.read_bytes() == before


def test_restore_uses_the_demo_data_with_demo(
    real_backup: Path, monkeypatch: pytest.MonkeyPatch, key_store: MemoryKeyStore
) -> None:
    typed_passphrase(monkeypatch, PASSPHRASE)

    launcher.main(["--demo", "--restore", str(real_backup)])

    assert profiles.demo_profile().database.is_file()
    assert profiles.demo_profile().key_service in key_store.entries


def test_restore_while_the_app_runs_asks_for_no_passphrase(
    real_backup: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def must_not_ask(prompt: str) -> str:
        raise AssertionError("asked for a passphrase")

    monkeypatch.setattr(launcher.getpass, "getpass", must_not_ask)

    with claim(profiles.real_profile()), pytest.raises(SystemExit, match="läuft"):
        launcher.main(["--restore", str(real_backup)])


def test_app_cannot_start_while_the_restore_asks_for_the_passphrase(
    real_backup: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    refused: list[bool] = []

    def start_app_meanwhile(prompt: str) -> str:
        with pytest.raises(AppRunning), claim(profiles.real_profile()):
            pass
        refused.append(True)
        return PASSPHRASE

    monkeypatch.setattr(launcher.getpass, "getpass", start_app_meanwhile)

    launcher.main(["--restore", str(real_backup)])

    assert refused == [True]


def test_restore_cannot_open_the_browser(real_backup: Path) -> None:
    with pytest.raises(SystemExit):
        launcher.main(["--open-browser", "--restore", str(real_backup)])
