"""Encrypted backups: writing one while the app runs, and restoring it safely."""

import os
import sqlite3
from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from fastapi.testclient import TestClient
from sqlcipher3 import dbapi2

from finance_overview import demo
from finance_overview.main import create_app
from finance_overview.storage import backup, errors, profiles
from finance_overview.storage.database import claim, open_database
from finance_overview.storage.profiles import Profile
from finance_overview.storage.schema import downgrade_schema, upgrade_schema

BASE = "http://127.0.0.1:8000"
PASSPHRASE = "invented passphrase ä'\" 42"  # noqa: S105 - invented
TODAY = date(2026, 7, 5)
COUNTS = "SELECT (SELECT count(*) FROM accounts), (SELECT count(*) FROM transactions)"


@pytest.fixture
def profile() -> Profile:
    return profiles.demo_profile()


@pytest.fixture
def filled(profile: Profile, key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profile, key_store)
    upgrade_schema(engine)
    demo.fill_if_empty(engine, TODAY)
    return engine


def counts(engine: sa.Engine) -> tuple[int, int]:
    with engine.connect() as connection:
        accounts, transactions = connection.exec_driver_sql(COUNTS).one()
    return accounts, transactions


def write_file(directory: Path, data: bytes) -> Path:
    path = directory / "invented.backup"
    path.write_bytes(data)
    return path


def new_computer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Another data directory, as on a computer without the original data."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "other-computer"))


def current_state(profile: Profile, key_store: MemoryKeyStore) -> tuple[bytes, dict]:
    return profile.database.read_bytes(), dict(key_store.entries)


@pytest.fixture
def existing(
    filled: sa.Engine, profile: Profile, key_store: MemoryKeyStore
) -> tuple[bytes, dict]:
    """Data that a failed restore must leave exactly as it is."""
    filled.dispose()
    return current_state(profile, key_store)


@pytest.fixture
def backup_file(filled: sa.Engine, tmp_path: Path) -> Path:
    return write_file(tmp_path, backup.create_backup(filled, PASSPHRASE))


def test_backup_restores_on_a_computer_without_the_keyring_entry(
    backup_file: Path,
    filled: sa.Engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = counts(filled)
    new_computer(monkeypatch, tmp_path)
    empty_keyring = MemoryKeyStore()
    target = profiles.demo_profile()

    backup.restore_backup(target, empty_keyring, backup_file, PASSPHRASE)

    assert list(empty_keyring.entries) == [target.key_service]
    restored = open_database(target, empty_keyring)
    upgrade_schema(restored)
    assert counts(restored) == expected
    assert expected[1] > 0


def test_backup_restores_document_links(
    filled: sa.Engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with filled.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO document_links (transaction_id, document_id, kind,"
            " confirmed_at, title) SELECT id, 7, 'receipt', '2026-07-01 08:00:00',"
            " 'Invented receipt' FROM transactions ORDER BY id LIMIT 1"
        )
    data = backup.create_backup(filled, PASSPHRASE)
    new_computer(monkeypatch, tmp_path)
    target, store = profiles.demo_profile(), MemoryKeyStore()

    backup.restore_backup(target, store, write_file(tmp_path, data), PASSPHRASE)

    with open_database(target, store).connect() as connection:
        links = connection.exec_driver_sql(
            "SELECT document_id, kind, title FROM document_links"
        ).all()
    assert links == [(7, "receipt", "Invented receipt")]


def test_backup_restores_periods_confirmed_as_empty(
    filled: sa.Engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with filled.begin() as connection:
        connection.exec_driver_sql(
            'INSERT INTO empty_periods (account_id, start, "end", confirmed_at)'
            " SELECT min(id), '2026-01-01', '2026-01-02', '2026-07-01 08:00:00'"
            " FROM accounts"
        )
    data = backup.create_backup(filled, PASSPHRASE)
    new_computer(monkeypatch, tmp_path)
    target, store = profiles.demo_profile(), MemoryKeyStore()

    backup.restore_backup(target, store, write_file(tmp_path, data), PASSPHRASE)

    with open_database(target, store).connect() as connection:
        periods = connection.exec_driver_sql(
            'SELECT start, "end" FROM empty_periods'
        ).all()
    assert periods == [("2026-01-01", "2026-01-02")]


def test_restore_replaces_data_and_keeps_the_previous_database(
    backup_file: Path, filled: sa.Engine, profile: Profile, key_store: MemoryKeyStore
) -> None:
    key = key_store.entries[profile.key_service]
    with filled.begin() as connection:
        connection.exec_driver_sql("DELETE FROM category_assignments")
        connection.exec_driver_sql("DELETE FROM transactions")
    filled.dispose()
    changed = profile.database.read_bytes()

    backup.restore_backup(profile, key_store, backup_file, PASSPHRASE)

    assert key_store.entries[profile.key_service] == key
    assert counts(open_database(profile, key_store))[1] > 0
    assert backup.previous_database(profile).read_bytes() == changed
    assert not list(profile.database.parent.glob("*.tmp"))


def test_backup_is_encrypted_with_the_passphrase(
    backup_file: Path, key_store: MemoryKeyStore
) -> None:
    content = backup_file.read_bytes()

    assert b"SQLite format 3" not in content
    assert b"Lebensmittel" not in content
    assert "Müßiggang".encode() not in content
    with pytest.raises(sqlite3.DatabaseError):
        sqlite3.connect(backup_file).execute("SELECT * FROM sqlite_master").fetchall()
    # It does not depend on the key in the keyring.
    for key in key_store.entries.values():
        connection = dbapi2.connect(backup_file)
        connection.execute("PRAGMA cipher_log_level = NONE")
        connection.execute(f"PRAGMA key = \"x'{key}'\"")
        with pytest.raises(dbapi2.DatabaseError):
            connection.execute("SELECT count(*) FROM sqlite_master").fetchall()


def test_backup_holds_committed_data_only(
    filled: sa.Engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = counts(filled)
    with filled.connect() as writer:
        # Not yet committed while the backup is taken.
        writer.exec_driver_sql(
            "INSERT INTO accounts (name, type) VALUES ('Invented', 'checking')"
        )
        data = backup.create_backup(filled, PASSPHRASE)
        writer.rollback()

    new_computer(monkeypatch, tmp_path)
    target, store = profiles.demo_profile(), MemoryKeyStore()
    backup.restore_backup(target, store, write_file(tmp_path, data), PASSPHRASE)
    assert counts(open_database(target, store)) == expected


def test_backup_leaves_no_file_behind(filled: sa.Engine, profile: Profile) -> None:
    before = set(profile.database.parent.iterdir())

    backup.create_backup(filled, PASSPHRASE)

    assert set(profile.database.parent.iterdir()) == before


def flip_byte(position: int) -> Callable[[bytes], bytes]:
    def damage(data: bytes) -> bytes:
        changed = bytearray(data)
        changed[position] ^= 0xFF
        return bytes(changed)

    return damage


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param(flip_byte(100), id="first page"),
        pytest.param(flip_byte(5000), id="later page"),
        pytest.param(lambda data: data[:-100], id="last bytes missing"),
        pytest.param(lambda data: data[: len(data) // 2], id="truncated"),
        pytest.param(lambda data: b"", id="empty"),
        pytest.param(lambda data: b"not a backup at all", id="other file"),
    ],
)
def test_damaged_backup_leaves_current_data_unchanged(
    backup_file: Path,
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
    damage: Callable[[bytes], bytes],
) -> None:
    backup_file.write_bytes(damage(backup_file.read_bytes()))

    with pytest.raises(errors.BackupUnreadable):
        backup.restore_backup(profile, key_store, backup_file, PASSPHRASE)
    assert current_state(profile, key_store) == existing


def test_wrong_passphrase_leaves_current_data_unchanged(
    backup_file: Path,
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
) -> None:
    with pytest.raises(errors.BackupUnreadable):
        backup.restore_backup(profile, key_store, backup_file, "wrong " + PASSPHRASE)
    assert current_state(profile, key_store) == existing


def test_wrong_passphrase_on_a_new_computer_creates_no_key(
    backup_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    new_computer(monkeypatch, tmp_path)
    store = MemoryKeyStore()

    with pytest.raises(errors.BackupUnreadable):
        backup.restore_backup(profiles.demo_profile(), store, backup_file, "wrong")
    assert store.entries == {}
    assert not profiles.demo_profile().database.exists()


def test_missing_file_is_refused(
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
    tmp_path: Path,
) -> None:
    with pytest.raises(errors.BackupUnreadable):
        backup.restore_backup(profile, key_store, tmp_path / "missing", PASSPHRASE)
    assert current_state(profile, key_store) == existing


def test_backup_of_a_newer_app_version_is_refused(
    filled: sa.Engine,
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
    tmp_path: Path,
) -> None:
    with filled.begin() as connection:
        connection.exec_driver_sql("UPDATE alembic_version SET version_num = '9999'")
    newer = write_file(tmp_path, backup.create_backup(filled, PASSPHRASE))
    with filled.begin() as connection:
        connection.exec_driver_sql("UPDATE alembic_version SET version_num = '0012'")
    filled.dispose()
    existing = current_state(profile, key_store)

    with pytest.raises(errors.SchemaTooNew):
        backup.restore_backup(profile, key_store, newer, PASSPHRASE)
    assert current_state(profile, key_store) == existing


def test_backup_of_an_older_schema_is_brought_up_to_date(
    profile: Profile,
    key_store: MemoryKeyStore,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    older = open_database(profile, key_store)
    upgrade_schema(older)
    downgrade_schema(older, "0001")
    with older.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO accounts VALUES (1, 'Invented', 'checking')"
        )
    data = backup.create_backup(older, PASSPHRASE)
    new_computer(monkeypatch, tmp_path)
    target, store = profiles.demo_profile(), MemoryKeyStore()

    backup.restore_backup(target, store, write_file(tmp_path, data), PASSPHRASE)

    restored = open_database(target, store)
    with restored.connect() as connection:
        version = connection.exec_driver_sql(
            "SELECT version_num FROM alembic_version"
        ).scalar_one()
        names = connection.exec_driver_sql("SELECT name FROM accounts").scalars().all()
    assert version == "0022"
    assert names == ["Invented"]


def test_other_encrypted_database_is_no_backup(
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
    tmp_path: Path,
) -> None:
    other = tmp_path / "other.sqlite3"
    connection = dbapi2.connect(other, isolation_level=None)
    connection.execute("PRAGMA key = 'invented'")
    connection.execute("CREATE TABLE note (text TEXT)")
    connection.close()

    with pytest.raises(errors.NotABackup):
        backup.restore_backup(profile, key_store, other, "invented")
    assert current_state(profile, key_store) == existing


def test_restore_is_refused_while_the_app_runs(
    backup_file: Path,
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
) -> None:
    with claim(profile), pytest.raises(errors.AppRunning):
        backup.restore_backup(profile, key_store, backup_file, PASSPHRASE)
    assert current_state(profile, key_store) == existing


def test_app_cannot_start_while_a_restore_runs(profile: Profile) -> None:
    with claim(profile), pytest.raises(errors.AppRunning), claim(profile):
        pass


def test_restore_runs_under_a_claim_that_the_caller_holds(
    backup_file: Path, profile: Profile, key_store: MemoryKeyStore
) -> None:
    with claim(profile) as claimed:
        backup.restore_backup(
            profile, key_store, backup_file, PASSPHRASE, claimed=claimed
        )
        with pytest.raises(errors.AppRunning), claim(profile):
            pass
    assert backup.previous_database(profile).exists()


def test_restore_refuses_a_claim_that_was_released(
    backup_file: Path,
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
) -> None:
    with claim(profile) as claimed:
        pass

    with pytest.raises(ValueError, match="claim"):
        backup.restore_backup(
            profile, key_store, backup_file, PASSPHRASE, claimed=claimed
        )
    assert current_state(profile, key_store) == existing


def test_restore_refuses_the_claim_of_other_data(
    backup_file: Path,
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
) -> None:
    with (
        claim(profiles.real_profile()) as claimed,
        pytest.raises(ValueError, match="claim"),
    ):
        backup.restore_backup(
            profile, key_store, backup_file, PASSPHRASE, claimed=claimed
        )
    assert current_state(profile, key_store) == existing


def test_unfinished_write_of_the_current_database_is_refused(
    backup_file: Path,
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
) -> None:
    journal = profile.database.with_name(profile.database.name + "-journal")
    journal.write_bytes(b"invented")

    with pytest.raises(errors.UnfinishedWrite):
        backup.restore_backup(profile, key_store, backup_file, PASSPHRASE)
    assert current_state(profile, key_store) == existing


def fail(*args: object, **kwargs: object) -> None:
    raise OSError


@pytest.mark.parametrize(
    "step",
    [
        pytest.param((os, "replace"), id="replacing"),
        pytest.param((os, "link"), id="keeping the previous one"),
        pytest.param((backup, "upgrade_schema"), id="updating the schema"),
        pytest.param((os, "fsync"), id="writing to disk"),
    ],
)
def test_interrupted_restore_leaves_current_data_unchanged(
    backup_file: Path,
    existing: tuple[bytes, dict],
    profile: Profile,
    key_store: MemoryKeyStore,
    monkeypatch: pytest.MonkeyPatch,
    step: tuple[object, str],
) -> None:
    monkeypatch.setattr(*step, fail)

    with pytest.raises(OSError):
        backup.restore_backup(profile, key_store, backup_file, PASSPHRASE)
    assert current_state(profile, key_store) == existing
    assert not list(profile.database.parent.glob("*.tmp"))


@pytest.fixture
def client(filled: sa.Engine) -> TestClient:
    app = create_app(database=filled)
    return TestClient(app, base_url=BASE, headers={"Origin": BASE})


def test_api_downloads_a_backup(
    client: TestClient,
    filled: sa.Engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = counts(filled)

    response = client.post("/api/backup", json={"passphrase": PASSPHRASE})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/octet-stream"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="finanzuebersicht-'
    )
    new_computer(monkeypatch, tmp_path)
    target, store = profiles.demo_profile(), MemoryKeyStore()
    backup.restore_backup(
        target, store, write_file(tmp_path, response.content), PASSPHRASE
    )
    assert counts(open_database(target, store)) == expected


@pytest.mark.parametrize(
    "body",
    [
        {"passphrase": "short"},
        {"passphrase": "x" * 1025},
        {"passphrase": " " * 20},
        {"passphrase": "invented\npassphrase"},
        {},
        {"passphrase": PASSPHRASE, "extra": 1},
    ],
)
def test_api_refuses_unsuitable_passphrases(client: TestClient, body: dict) -> None:
    response = client.post("/api/backup", json=body)

    assert response.status_code == 422
    assert PASSPHRASE not in response.text
