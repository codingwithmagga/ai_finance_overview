import os
import sqlite3
import stat
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from conftest import MemoryKeyStore

from finance_overview.storage import errors, profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.profiles import Profile

MARKER = "Invented Bakery"
OTHER_KEY = "0f" * 32


@pytest.fixture
def real() -> Profile:
    return profiles.real_profile()


@pytest.fixture
def demo() -> Profile:
    return profiles.demo_profile()


def write_marker(engine: sa.Engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE note (text TEXT NOT NULL)")
        connection.execute(sa.text("INSERT INTO note VALUES (:t)"), {"t": MARKER})
    engine.dispose()


def read_marker(engine: sa.Engine) -> str:
    with engine.connect() as connection:
        return connection.exec_driver_sql("SELECT text FROM note").scalar_one()


def mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def test_data_is_stored_in_the_user_data_directory(
    real: Profile, data_home: Path
) -> None:
    assert real.database.parent == data_home / "finance-overview"


@pytest.mark.parametrize("value", [None, "", "relative/path"])
def test_unusable_data_home_falls_back_to_the_default(
    monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    if value is None:
        monkeypatch.delenv("XDG_DATA_HOME")
    else:
        monkeypatch.setenv("XDG_DATA_HOME", value)

    expected = Path.home() / ".local" / "share" / "finance-overview"
    assert profiles.real_profile().database.parent == expected


def test_data_inside_the_repository_is_refused(
    monkeypatch: pytest.MonkeyPatch, key_store: MemoryKeyStore
) -> None:
    inside = profiles.REPOSITORY / "invented-data"
    monkeypatch.setenv("XDG_DATA_HOME", str(inside))

    with pytest.raises(errors.UnsafeLocation):
        open_database(profiles.real_profile(), key_store)
    assert not inside.exists()
    assert key_store.entries == {}


def test_first_start_creates_a_key_and_an_encrypted_database(
    real: Profile, key_store: MemoryKeyStore
) -> None:
    write_marker(open_database(real, key_store))

    key = key_store.entries[real.key_service]
    assert len(bytes.fromhex(key)) == 32
    content = real.database.read_bytes()
    assert content
    assert not content.startswith(b"SQLite format 3")
    assert MARKER.encode() not in content
    with pytest.raises(sqlite3.DatabaseError):
        sqlite3.connect(real.database).execute("SELECT * FROM sqlite_master")


def test_new_database_is_encrypted_before_any_table_exists(
    real: Profile, key_store: MemoryKeyStore
) -> None:
    open_database(real, key_store).dispose()

    assert real.database.stat().st_size > 0
    key_store.entries[real.key_service] = OTHER_KEY
    with pytest.raises(errors.DatabaseUnreadable):
        open_database(real, key_store)


def test_later_start_reuses_key_and_data(
    real: Profile, key_store: MemoryKeyStore
) -> None:
    write_marker(open_database(real, key_store))
    key = key_store.entries[real.key_service]

    assert read_marker(open_database(real, key_store)) == MARKER
    assert key_store.entries[real.key_service] == key


def test_every_installation_gets_its_own_key(
    real: Profile, demo: Profile, key_store: MemoryKeyStore
) -> None:
    open_database(real, key_store)
    open_database(demo, key_store)

    assert len(set(key_store.entries.values())) == 2


def test_missing_key_fails_and_changes_nothing(
    real: Profile, key_store: MemoryKeyStore
) -> None:
    write_marker(open_database(real, key_store))
    content = real.database.read_bytes()
    key_store.entries.clear()

    with pytest.raises(errors.KeyMissing):
        open_database(real, key_store)

    assert key_store.entries == {}
    assert real.database.read_bytes() == content


def test_wrong_key_fails_without_revealing_it(
    real: Profile,
    key_store: MemoryKeyStore,
    capfd: pytest.CaptureFixture[str],
) -> None:
    write_marker(open_database(real, key_store))
    content = real.database.read_bytes()
    key_store.entries[real.key_service] = OTHER_KEY

    with pytest.raises(errors.DatabaseUnreadable) as failure:
        open_database(real, key_store)

    assert OTHER_KEY not in str(failure.value)
    output = capfd.readouterr()
    assert output.out == output.err == ""
    assert real.database.read_bytes() == content


@pytest.mark.parametrize("value", ["", "abc", "g" * 64, "0f" * 31, "0f" * 32 + "'"])
def test_malformed_key_is_rejected(
    real: Profile, key_store: MemoryKeyStore, value: str
) -> None:
    key_store.entries[real.key_service] = value

    with pytest.raises(errors.KeyInvalid):
        open_database(real, key_store)
    assert not real.database.exists()


def test_unencrypted_database_is_never_used(
    real: Profile, key_store: MemoryKeyStore
) -> None:
    real.database.parent.mkdir(parents=True)
    plain = sqlite3.connect(real.database)
    plain.execute("CREATE TABLE note (text TEXT)")
    plain.close()
    content = real.database.read_bytes()
    key_store.entries[real.key_service] = OTHER_KEY

    with pytest.raises(errors.DatabaseUnreadable):
        open_database(real, key_store)
    assert real.database.read_bytes() == content


class BrokenKeyStore:
    def __init__(self, failing: str) -> None:
        self.failing = failing

    def read(self, service: str) -> str | None:
        if self.failing == "read":
            raise errors.KeyringUnavailable
        return None

    def write(self, service: str, key: str) -> None:
        if self.failing == "write":
            raise errors.KeyringUnavailable


@pytest.mark.parametrize("failing", ["read", "write", "silently"])
def test_unavailable_keyring_creates_no_database(real: Profile, failing: str) -> None:
    # "silently": the keyring accepts the key but does not keep it.
    with pytest.raises(errors.KeyringUnavailable):
        open_database(real, BrokenKeyStore(failing))

    assert not real.database.exists()


def test_files_are_private_even_with_a_permissive_umask(
    real: Profile, key_store: MemoryKeyStore
) -> None:
    previous = os.umask(0)
    try:
        engine = open_database(real, key_store)
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE note (text TEXT)")
            files = list(real.database.parent.iterdir())
            assert any(file.name.endswith("-journal") for file in files)
            assert {mode(file) for file in files} == {0o600}
        engine.dispose()
    finally:
        os.umask(previous)

    assert mode(real.database.parent) == 0o700


def test_loose_permissions_are_tightened(
    real: Profile, key_store: MemoryKeyStore
) -> None:
    open_database(real, key_store).dispose()
    real.database.parent.chmod(0o755)
    real.database.chmod(0o644)

    open_database(real, key_store).dispose()

    assert mode(real.database.parent) == 0o700
    assert mode(real.database) == 0o600


@pytest.mark.parametrize("link", ["directory", "database"])
def test_demo_mode_does_not_follow_links_to_real_data(
    real: Profile, demo: Profile, key_store: MemoryKeyStore, link: str
) -> None:
    write_marker(open_database(real, key_store))
    if link == "directory":
        demo.database.parent.symlink_to(real.database.parent)
    else:
        demo.database.parent.mkdir()
        demo.database.symlink_to(real.database)

    with pytest.raises(errors.UnsafeLocation):
        open_database(demo, key_store)


def test_demo_mode_cannot_open_a_copy_of_the_real_database(
    real: Profile, demo: Profile, key_store: MemoryKeyStore
) -> None:
    write_marker(open_database(real, key_store))
    demo.database.parent.mkdir()
    demo.database.write_bytes(real.database.read_bytes())
    key_store.reads.clear()

    with pytest.raises(errors.StorageError):
        open_database(demo, key_store)

    assert real.key_service not in key_store.reads


def test_demo_has_its_own_database_and_key(real: Profile, demo: Profile) -> None:
    assert demo.database.parent != real.database.parent
    assert demo.key_service != real.key_service


def test_failed_schema_change_is_rolled_back(
    real: Profile, key_store: MemoryKeyStore
) -> None:
    engine = open_database(real, key_store)

    with pytest.raises(RuntimeError), engine.begin() as connection:
        operations = Operations(MigrationContext.configure(connection))
        operations.create_table("half_done", sa.Column("id", sa.Integer))
        raise RuntimeError("invented failure")

    with engine.connect() as connection:
        assert sa.inspect(connection).get_table_names() == []


def test_foreign_keys_are_enforced(real: Profile, key_store: MemoryKeyStore) -> None:
    engine = open_database(real, key_store)

    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1


def test_database_errors_hide_values(real: Profile, key_store: MemoryKeyStore) -> None:
    engine = open_database(real, key_store)

    with pytest.raises(sa.exc.DatabaseError) as failure, engine.begin() as connection:
        connection.execute(sa.text("INSERT INTO missing VALUES (:t)"), {"t": MARKER})

    assert MARKER not in str(failure.value)


def test_engine_never_creates_a_replacement_database(
    real: Profile, key_store: MemoryKeyStore
) -> None:
    engine = open_database(real, key_store)
    engine.dispose()
    real.database.unlink()

    with pytest.raises(sa.exc.OperationalError):
        engine.connect()
    assert not real.database.exists()
