"""Encrypted backups that the app writes on its own into a folder of the user.

The settings and the record of the runs are kept in the settings table; the
passphrase only in the keyring, next to the database key. A run writes no
network requests: the folder is a local path, which may be a mounted share.
"""

import errno
import json
import os
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Literal

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview.config import AUTOMATIC_BACKUP_DEFAULT_KEEP
from finance_overview.storage import keys
from finance_overview.storage.backup import (
    automatic_backups,
    data_fingerprint,
    rotate_backups,
    write_backup_file,
)
from finance_overview.storage.errors import KeyringUnavailable, StorageError
from finance_overview.storage.models import Setting
from finance_overview.storage.profiles import REPOSITORY

SETTINGS_KEY = "automatic_backup"
STATE_KEY = "automatic_backup_state"

Interval = Literal["daily", "weekly"]
INTERVALS: dict[Interval, timedelta] = {
    "daily": timedelta(days=1),
    "weekly": timedelta(weeks=1),
}


class Problem(StrEnum):
    """Why a run or a setting failed; codes only, never paths or data."""

    FOLDER_REQUIRED = "backup_folder_required"
    FOLDER_NOT_ABSOLUTE = "backup_folder_not_absolute"
    FOLDER_MISSING = "backup_folder_missing"
    FOLDER_NOT_WRITABLE = "backup_folder_not_writable"
    FOLDER_IN_REPOSITORY = "backup_folder_in_repository"
    PASSPHRASE_REQUIRED = "backup_passphrase_required"  # noqa: S105 (a code)
    KEYRING_UNAVAILABLE = "keyring_unavailable"
    DISK_FULL = "backup_disk_full"
    WRITE_FAILED = "backup_write_failed"
    CHECK_FAILED = "backup_check_failed"


class BackupRefused(Exception):
    def __init__(self, problem: Problem) -> None:
        super().__init__(problem)
        self.problem = problem


@dataclass(frozen=True)
class BackupSettings:
    enabled: bool = False
    folder: str | None = None
    interval: Interval = "daily"
    keep: int = AUTOMATIC_BACKUP_DEFAULT_KEEP


@dataclass(frozen=True)
class BackupState:
    """What the runs left behind; all times in UTC."""

    last_backup_at: datetime | None = None
    last_backup_file: str | None = None
    # The last time the newest backup was found to hold the current data.
    current_at: datetime | None = None
    last_attempt_at: datetime | None = None
    last_problem: Problem | None = None
    fingerprint: str | None = None


@dataclass(frozen=True)
class PassphraseVault:
    """The passphrase entry of this data set in the keyring."""

    store: keys.PassphraseStore
    service: str

    def read(self) -> str | None:
        return self.store.read_passphrase(self.service)

    def write(self, passphrase: str) -> None:
        self.store.write_passphrase(self.service, passphrase)

    def delete(self) -> None:
        self.store.delete_passphrase(self.service)


@dataclass(frozen=True)
class AutomaticBackups:
    """What the app needs to write automatic backups of one data set."""

    vault: PassphraseVault
    # The folder of the database, to warn about backups on the same disk.
    data_directory: Path


# One run at a time, whether started by the schedule or by the user.
_running = threading.Lock()


def load_settings(session: Session) -> BackupSettings:
    stored = session.get(Setting, SETTINGS_KEY)
    if stored is None:
        return BackupSettings()
    return BackupSettings(**json.loads(stored.value))


def load_state(session: Session) -> BackupState:
    stored = session.get(Setting, STATE_KEY)
    if stored is None:
        return BackupState()
    values = json.loads(stored.value)
    for name in ("last_backup_at", "current_at", "last_attempt_at"):
        if values[name] is not None:
            values[name] = datetime.fromisoformat(values[name])
    if values["last_problem"] is not None:
        values["last_problem"] = Problem(values["last_problem"])
    return BackupState(**values)


def save_settings(
    session: Session,
    vault: PassphraseVault,
    settings: BackupSettings,
    passphrase: str | None,
) -> None:
    """Store the settings, and the passphrase if one is given.

    Switching off removes the passphrase from the keyring: nothing is written
    then, so nothing needs it.
    """
    if settings.enabled:
        check_folder(settings.folder)
        if passphrase is not None:
            _guarded(lambda: vault.write(passphrase))
        elif _guarded(vault.read) is None:
            raise BackupRefused(Problem.PASSPHRASE_REQUIRED)
    else:
        _guarded(vault.delete)
    _store(session, SETTINGS_KEY, asdict(settings))


def check_folder(folder: str | None) -> Path:
    """The folder, if a backup can be written there."""
    if not folder:
        raise BackupRefused(Problem.FOLDER_REQUIRED)
    path = Path(folder)
    if not path.is_absolute():
        raise BackupRefused(Problem.FOLDER_NOT_ABSOLUTE)
    if path.resolve().is_relative_to(REPOSITORY):
        raise BackupRefused(Problem.FOLDER_IN_REPOSITORY)
    if not path.is_dir():
        raise BackupRefused(Problem.FOLDER_MISSING)
    if not os.access(path, os.W_OK | os.X_OK):
        raise BackupRefused(Problem.FOLDER_NOT_WRITABLE)
    return path


def same_filesystem(folder: str | None, data_directory: Path) -> bool:
    """Whether a disk failure would take the backups along with the data."""
    if not folder:
        return False
    try:
        return Path(folder).stat().st_dev == data_directory.stat().st_dev
    except OSError:
        return False


def is_due(settings: BackupSettings, state: BackupState, now: datetime) -> bool:
    if not settings.enabled:
        return False
    if state.current_at is None:
        return True
    return now - state.current_at >= INTERVALS[settings.interval]


def is_stale(settings: BackupSettings, state: BackupState, now: datetime) -> bool:
    """No current backup for longer than two intervals."""
    if not settings.enabled:
        return False
    if state.current_at is None:
        return True
    return now - state.current_at > 2 * INTERVALS[settings.interval]


def run_if_due(
    engine: sa.Engine, vault: PassphraseVault, now: datetime | None = None
) -> None:
    """Write a backup if the interval has passed, as at the start of the app."""
    now = now or datetime.now(UTC)
    with Session(engine) as session:
        due = is_due(load_settings(session), load_state(session), now)
    if due:
        run(engine, vault, now)


def run(
    engine: sa.Engine,
    vault: PassphraseVault,
    now: datetime | None = None,
    *,
    force: bool = False,
) -> BackupState:
    """Write, check, and rotate a backup, and record how it went.

    Without `force`, nothing is written if the data did not change since the
    last backup. A failure leaves the earlier backups as they are.
    """
    now = now or datetime.now(UTC)
    with _running:
        with Session(engine) as session:
            settings = load_settings(session)
            state = load_state(session)
        if not settings.enabled:
            return state
        try:
            state = _write(engine, vault, settings, state, now, force=force)
        except BackupRefused as refused:
            state = replace(state, last_attempt_at=now, last_problem=refused.problem)
        with Session(engine) as session, session.begin():
            _store(session, STATE_KEY, _serialized(state))
        return state


def _write(
    engine: sa.Engine,
    vault: PassphraseVault,
    settings: BackupSettings,
    state: BackupState,
    now: datetime,
    *,
    force: bool,
) -> BackupState:
    folder = check_folder(settings.folder)
    fingerprint = data_fingerprint(engine, ignored_setting=STATE_KEY)
    newest = automatic_backups(folder)
    unchanged = (
        fingerprint == state.fingerprint
        and state.last_backup_file is not None
        and any(path.name == state.last_backup_file for path in newest)
    )
    if unchanged and not force:
        return replace(state, current_at=now, last_attempt_at=now, last_problem=None)
    passphrase = _guarded(vault.read)
    if passphrase is None:
        raise BackupRefused(Problem.PASSPHRASE_REQUIRED)
    try:
        written = write_backup_file(engine, passphrase, folder, now)
        rotate_backups(folder, settings.keep)
    except StorageError as error:
        raise BackupRefused(Problem.CHECK_FAILED) from error
    except OSError as error:
        full = error.errno in (errno.ENOSPC, errno.EDQUOT)
        raise BackupRefused(
            Problem.DISK_FULL if full else Problem.WRITE_FAILED
        ) from error
    return BackupState(
        last_backup_at=now,
        last_backup_file=written.name,
        current_at=now,
        last_attempt_at=now,
        last_problem=None,
        fingerprint=fingerprint,
    )


def _guarded[T](action: Callable[[], T]) -> T:
    try:
        return action()
    except KeyringUnavailable as error:
        raise BackupRefused(Problem.KEYRING_UNAVAILABLE) from error


def _serialized(state: BackupState) -> dict[str, object]:
    values = asdict(state)
    for name in ("last_backup_at", "current_at", "last_attempt_at"):
        if values[name] is not None:
            values[name] = values[name].isoformat()
    return values


def _store(session: Session, key: str, values: dict[str, object]) -> None:
    value = json.dumps(values)
    stored = session.get(Setting, key)
    if stored is None:
        session.add(Setting(key=key, value=value))
    else:
        stored.value = value
