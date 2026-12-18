"""Automatic backups: settings, runs, checks, rotation, and restoring them."""

import errno
import os
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa
from conftest import MemoryKeyStore
from sqlalchemy.orm import Session

from finance_overview import automatic_backups as auto
from finance_overview import demo
from finance_overview.storage import backup, profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.errors import BackupUnreadable
from finance_overview.storage.models import Account, AccountType, Setting
from finance_overview.storage.profiles import REPOSITORY
from finance_overview.storage.schema import upgrade_schema

PASSPHRASE = "invented passphrase ä'\" 42"  # noqa: S105 - invented
NOW = datetime(2026, 7, 5, 8, 30, tzinfo=UTC)
COUNTS = "SELECT (SELECT count(*) FROM accounts), (SELECT count(*) FROM transactions)"


@pytest.fixture
def engine(key_store: MemoryKeyStore) -> sa.Engine:
    engine = open_database(profiles.demo_profile(), key_store)
    upgrade_schema(engine)
    demo.fill_if_empty(engine, date(2026, 7, 1))
    return engine


@pytest.fixture
def vault(key_store: MemoryKeyStore) -> auto.PassphraseVault:
    return auto.PassphraseVault(key_store, "invented-service")


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    path = tmp_path / "backups"
    path.mkdir()
    return path


def configure(
    engine: sa.Engine,
    vault: auto.PassphraseVault,
    folder: Path | str,
    passphrase: str | None = PASSPHRASE,
    **changes: object,
) -> None:
    settings = auto.BackupSettings(enabled=True, folder=str(folder))
    with Session(engine) as session, session.begin():
        auto.save_settings(session, vault, replace(settings, **changes), passphrase)


def change_data(engine: sa.Engine, name: str = "Invented") -> None:
    with Session(engine) as session, session.begin():
        session.add(Account(name=name, type=AccountType.CHECKING))


def counts(engine: sa.Engine) -> tuple[int, int]:
    with engine.connect() as connection:
        accounts, transactions = connection.exec_driver_sql(COUNTS).one()
    return accounts, transactions


def names(folder: Path) -> list[str]:
    return sorted(entry.name for entry in folder.iterdir())


def stored_settings(engine: sa.Engine) -> str:
    with Session(engine) as session:
        return " ".join(s.value for s in session.scalars(sa.select(Setting)))


# Off


def test_nothing_is_written_while_switched_off(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    state = auto.run(engine, vault, NOW, force=True)
    auto.run_if_due(engine, vault, NOW)

    assert names(folder) == []
    assert state == auto.BackupState()


def test_switching_off_needs_no_passphrase_and_removes_it(
    engine: sa.Engine,
    vault: auto.PassphraseVault,
    folder: Path,
    key_store: MemoryKeyStore,
) -> None:
    configure(engine, vault, folder)

    with Session(engine) as session, session.begin():
        auto.save_settings(session, vault, auto.BackupSettings(), None)

    assert key_store.passphrases == {}


# Settings


def test_passphrase_is_kept_in_the_keyring_only(
    engine: sa.Engine,
    vault: auto.PassphraseVault,
    folder: Path,
    key_store: MemoryKeyStore,
) -> None:
    configure(engine, vault, folder)
    auto.run(engine, vault, NOW)

    assert key_store.passphrases == {"invented-service": PASSPHRASE}
    assert PASSPHRASE not in stored_settings(engine)
    with Session(engine) as session:
        assert auto.load_settings(session) == auto.BackupSettings(
            enabled=True, folder=str(folder)
        )


def test_switching_on_needs_a_passphrase(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    with pytest.raises(auto.BackupRefused) as refused:
        configure(engine, vault, folder, passphrase=None)

    assert refused.value.problem is auto.Problem.PASSPHRASE_REQUIRED


def test_a_stored_passphrase_is_kept_when_none_is_given(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    configure(engine, vault, folder)

    configure(engine, vault, folder, passphrase=None, interval="weekly")

    assert vault.read() == PASSPHRASE


@pytest.mark.parametrize(
    ("folder_text", "problem"),
    [
        ("", auto.Problem.FOLDER_REQUIRED),
        ("relative/folder", auto.Problem.FOLDER_NOT_ABSOLUTE),
        (str(REPOSITORY / "backups"), auto.Problem.FOLDER_IN_REPOSITORY),
        (str(REPOSITORY), auto.Problem.FOLDER_IN_REPOSITORY),
    ],
)
def test_unusable_folders_are_refused(
    engine: sa.Engine,
    vault: auto.PassphraseVault,
    folder_text: str,
    problem: auto.Problem,
) -> None:
    with pytest.raises(auto.BackupRefused) as refused:
        configure(engine, vault, folder_text)

    assert refused.value.problem is problem


def test_missing_folder_is_refused(
    engine: sa.Engine, vault: auto.PassphraseVault, tmp_path: Path
) -> None:
    with pytest.raises(auto.BackupRefused) as refused:
        configure(engine, vault, tmp_path / "missing")

    assert refused.value.problem is auto.Problem.FOLDER_MISSING


def test_folder_on_the_same_disk_as_the_data_is_noticed(
    folder: Path, tmp_path: Path
) -> None:
    assert auto.same_filesystem(str(folder), tmp_path)
    assert not auto.same_filesystem(str(folder / "missing"), tmp_path)
    assert not auto.same_filesystem(None, tmp_path)


def test_keyring_failure_is_reported(
    engine: sa.Engine,
    vault: auto.PassphraseVault,
    folder: Path,
    key_store: MemoryKeyStore,
) -> None:
    key_store.unavailable = True

    with pytest.raises(auto.BackupRefused) as refused:
        configure(engine, vault, folder)

    assert refused.value.problem is auto.Problem.KEYRING_UNAVAILABLE


# Runs


def test_backup_restores_on_a_computer_without_the_keyring_entry(
    engine: sa.Engine,
    vault: auto.PassphraseVault,
    folder: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure(engine, vault, folder)
    expected = counts(engine)

    state = auto.run(engine, vault, NOW)

    assert names(folder) == ["finanzuebersicht-auto-2026-07-05T083000Z.backup"]
    assert state.last_backup_file == names(folder)[0]
    assert state.last_problem is None
    assert oct((folder / names(folder)[0]).stat().st_mode & 0o777) == "0o600"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "other-computer"))
    target, store = profiles.demo_profile(), MemoryKeyStore()
    backup.restore_backup(target, store, folder / names(folder)[0], PASSPHRASE)
    assert counts(open_database(target, store)) == expected
    assert expected[1] > 0


def test_unchanged_data_writes_no_second_backup(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    configure(engine, vault, folder)
    auto.run(engine, vault, NOW)
    later = NOW + timedelta(days=1)

    state = auto.run(engine, vault, later)

    assert len(names(folder)) == 1
    assert state.current_at == later
    assert state.last_backup_at == NOW


def test_changed_data_writes_a_new_backup(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    configure(engine, vault, folder)
    auto.run(engine, vault, NOW)
    change_data(engine)

    auto.run(engine, vault, NOW + timedelta(days=1))

    assert len(names(folder)) == 2


def test_a_forced_run_writes_even_without_changes(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    configure(engine, vault, folder)
    auto.run(engine, vault, NOW)

    auto.run(engine, vault, NOW + timedelta(minutes=1), force=True)

    assert len(names(folder)) == 2


def test_a_deleted_backup_is_written_again(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    configure(engine, vault, folder)
    auto.run(engine, vault, NOW)
    (folder / names(folder)[0]).unlink()

    auto.run(engine, vault, NOW + timedelta(days=1))

    assert len(names(folder)) == 1


def test_rotation_keeps_the_newest_and_never_touches_other_files(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    foreign = [
        "finanzuebersicht-2026-01-01.backup",
        "finanzuebersicht-auto-2020-01-01T000000Z.backup.txt",
        "finanzuebersicht-auto-old.backup",
        "notes.txt",
    ]
    for name in foreign:
        (folder / name).write_text("invented")
    (folder / "finanzuebersicht-auto-2019-01-01T000000Z.backup").mkdir()
    configure(engine, vault, folder, keep=2)

    for day in range(3):
        change_data(engine, f"Invented {day}")
        auto.run(engine, vault, NOW + timedelta(days=day))

    assert names(folder) == sorted(
        [
            *foreign,
            "finanzuebersicht-auto-2019-01-01T000000Z.backup",
            "finanzuebersicht-auto-2026-07-06T083000Z.backup",
            "finanzuebersicht-auto-2026-07-07T083000Z.backup",
        ]
    )


def test_unwritable_folder_fails_visibly_and_keeps_earlier_backups(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    configure(engine, vault, folder)
    auto.run(engine, vault, NOW)
    change_data(engine)
    folder.chmod(0o500)
    try:
        state = auto.run(engine, vault, NOW + timedelta(days=1))
    finally:
        folder.chmod(0o700)

    assert state.last_problem is auto.Problem.FOLDER_NOT_WRITABLE
    assert state.last_backup_at == NOW
    assert names(folder) == ["finanzuebersicht-auto-2026-07-05T083000Z.backup"]


def test_missing_folder_at_run_time_is_reported(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    configure(engine, vault, folder)
    folder.rmdir()

    state = auto.run(engine, vault, NOW)

    assert state.last_problem is auto.Problem.FOLDER_MISSING
    with Session(engine) as session:
        assert auto.load_state(session) == state


def test_full_disk_leaves_no_partial_file(
    engine: sa.Engine,
    vault: auto.PassphraseVault,
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure(engine, vault, folder)

    def full(*_: object) -> None:
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    monkeypatch.setattr(backup, "verify_backup", full)

    state = auto.run(engine, vault, NOW)

    assert state.last_problem is auto.Problem.DISK_FULL
    assert names(folder) == []


def test_damaged_backup_is_noticed_and_never_named_as_one(
    engine: sa.Engine,
    vault: auto.PassphraseVault,
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    configure(engine, vault, folder)

    def damaged(*_: object) -> None:
        raise BackupUnreadable

    monkeypatch.setattr(backup, "verify_backup", damaged)

    state = auto.run(engine, vault, NOW)

    assert state.last_problem is auto.Problem.CHECK_FAILED
    assert names(folder) == []


def test_lost_passphrase_is_reported(
    engine: sa.Engine,
    vault: auto.PassphraseVault,
    folder: Path,
    key_store: MemoryKeyStore,
) -> None:
    configure(engine, vault, folder)
    key_store.passphrases.clear()

    state = auto.run(engine, vault, NOW)

    assert state.last_problem is auto.Problem.PASSPHRASE_REQUIRED
    assert names(folder) == []


def test_partial_file_is_not_a_backup(folder: Path) -> None:
    (folder / ".finanzuebersicht-auto-0123456789abcdef.partial").write_text("x")

    assert backup.automatic_backups(folder) == []


# Schedule


def test_a_run_is_due_at_the_first_start_and_after_the_interval(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    configure(engine, vault, folder, interval="weekly")

    auto.run_if_due(engine, vault, NOW)
    change_data(engine)
    auto.run_if_due(engine, vault, NOW + timedelta(days=6))
    assert len(names(folder)) == 1

    # As after a start that missed the run while the app was closed.
    auto.run_if_due(engine, vault, NOW + timedelta(days=9))
    assert len(names(folder)) == 2


def test_a_failed_run_is_tried_again_at_the_next_check(
    engine: sa.Engine, vault: auto.PassphraseVault, folder: Path
) -> None:
    configure(engine, vault, folder)
    folder.chmod(0o500)
    try:
        auto.run_if_due(engine, vault, NOW)
    finally:
        folder.chmod(0o700)

    auto.run_if_due(engine, vault, NOW + timedelta(minutes=15))

    assert len(names(folder)) == 1


@pytest.mark.parametrize(
    ("interval", "age", "stale"),
    [
        ("daily", timedelta(days=2), False),
        ("daily", timedelta(days=2, seconds=1), True),
        ("weekly", timedelta(days=13), False),
        ("weekly", timedelta(days=15), True),
    ],
)
def test_backups_are_stale_after_two_intervals(
    interval: auto.Interval, age: timedelta, stale: bool
) -> None:
    settings = auto.BackupSettings(enabled=True, folder="/x", interval=interval)
    state = auto.BackupState(current_at=NOW)

    assert auto.is_stale(settings, state, NOW + age) is stale
    assert auto.is_stale(settings, auto.BackupState(), NOW)
    assert not auto.is_stale(auto.BackupSettings(), auto.BackupState(), NOW)
