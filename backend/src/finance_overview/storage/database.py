"""Open the SQLCipher database of a profile, creating it on the first start."""

import fcntl
import os
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import sqlalchemy as sa
from sqlcipher3 import dbapi2

from finance_overview.storage import keys
from finance_overview.storage.errors import (
    AppRunning,
    DatabaseUnreadable,
    KeyInvalid,
    KeyMissing,
    KeyringUnavailable,
    StorageError,
    UnsafeLocation,
)
from finance_overview.storage.profiles import REPOSITORY, Profile

DIRECTORY_MODE = 0o700
FILE_MODE = 0o600
# Written once so that a new database is encrypted on disk from the start.
APPLICATION_ID = 0x46494E41
LOCK_NAME = ".lock"
# Held while the app uses the data, and while a backup is restored into it.
CLAIM_NAME = ".running"


def fold_text(value: str | None) -> str | None:
    """Text as compared by searches: Unicode-normalized and case-insensitive."""
    if value is None:
        return None
    return unicodedata.normalize("NFC", value).casefold()


def open_database(profile: Profile, key_store: keys.KeyStore) -> sa.Engine:
    """Return an engine for the encrypted database, or raise a StorageError.

    A key is only created while there is no data that it would have to open.
    """
    path = profile.database
    prepare_directory(path.parent)
    with exclusive(path.parent / LOCK_NAME):
        refuse_link(path)
        is_new = not path.exists() or path.stat().st_size == 0
        key = load_key(profile, key_store, may_create=is_new)
        # SQLite gives its journal files the same mode as the database.
        make_private_file(path)
        connection = connect(path, key)
        try:
            if is_new:
                connection.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        finally:
            connection.close()
    return create_engine(path, key)


def prepare_directory(directory: Path) -> None:
    if directory.resolve().is_relative_to(REPOSITORY):
        raise UnsafeLocation
    refuse_link(directory)
    directory.mkdir(mode=DIRECTORY_MODE, parents=True, exist_ok=True)
    if directory.stat().st_uid != os.getuid():
        raise UnsafeLocation
    directory.chmod(DIRECTORY_MODE)


def refuse_link(path: Path) -> None:
    # A link could lead the demo to the real data.
    if path.is_symlink():
        raise UnsafeLocation


def make_private_file(path: Path) -> None:
    # An existing file is not opened: closing it again would drop the locks
    # that SQLite holds on it in this process.
    if path.exists():
        path.chmod(FILE_MODE)
        return
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL, FILE_MODE)
    try:
        # The umask may have removed permissions that the owner needs.
        os.fchmod(descriptor, FILE_MODE)
    finally:
        os.close(descriptor)


@contextmanager
def exclusive(lock: Path) -> Iterator[None]:
    """Keep two starting processes from creating two different keys."""
    refuse_link(lock)
    make_private_file(lock)
    with lock.open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


@dataclass
class Claim:
    """Proof that this process uses the data in a directory alone."""

    directory: Path
    held: bool = True


@contextmanager
def claim(profile: Profile) -> Iterator[Claim]:
    """Use the data of a profile alone, or raise AppRunning.

    The operating system releases the lock when the process ends, also when
    it is killed. The lock conflicts even with a second claim in the same
    process, so code that already holds one passes it on instead.
    """
    directory = profile.database.parent
    prepare_directory(directory)
    lock = directory / CLAIM_NAME
    refuse_link(lock)
    make_private_file(lock)
    with lock.open("rb") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise AppRunning from error
        held = Claim(directory)
        try:
            yield held
        finally:
            held.held = False


def load_key(profile: Profile, key_store: keys.KeyStore, may_create: bool) -> str:
    key = key_store.read(profile.key_service)
    if key is None:
        if not may_create:
            raise KeyMissing
        key = keys.generate_key()
        key_store.write(profile.key_service, key)
        # Data encrypted with a key that was not kept would be lost.
        if key_store.read(profile.key_service) != key:
            raise KeyringUnavailable
    # Checked strictly because the key becomes part of a PRAGMA statement.
    if not keys.KEY_PATTERN.fullmatch(key):
        raise KeyInvalid
    return key


def connect(path: Path, key: str) -> dbapi2.Connection:
    # mode=rw: a missing database is an error, not a reason to create one.
    # isolation_level=None: SQLAlchemy starts transactions itself, see below.
    connection = dbapi2.connect(
        f"{path.as_uri()}?mode=rw",
        uri=True,
        check_same_thread=False,
        isolation_level=None,
    )
    try:
        # SQLCipher would otherwise write its own messages to stderr.
        connection.execute("PRAGMA cipher_log_level = NONE")
        connection.execute(f"PRAGMA key = \"x'{key}'\"")
        # Plain SQLite ignores PRAGMA key without complaint.
        if connection.execute("PRAGMA cipher_version").fetchone() is None:
            raise StorageError
        connection.execute("PRAGMA foreign_keys = ON")
        # SQLite folds the case of ASCII letters only; searches need umlauts too.
        connection.create_function("fold", 1, fold_text, deterministic=True)
        connection.execute("SELECT count(*) FROM sqlite_master")
    except dbapi2.OperationalError as error:
        connection.close()
        raise StorageError from error
    except dbapi2.DatabaseError as error:
        connection.close()
        raise DatabaseUnreadable from error
    except StorageError:
        connection.close()
        raise
    return connection


def create_engine(path: Path, key: str) -> sa.Engine:
    engine = sa.create_engine(
        # The key must not appear in the URL, which SQLAlchemy may print.
        "sqlite://",
        module=dbapi2,
        creator=lambda: connect(path, key),
        poolclass=sa.pool.QueuePool,
        # Error messages must not repeat stored values.
        hide_parameters=True,
    )

    # Without this, schema changes run outside the transaction and a failed
    # migration would leave the database half changed.
    @sa.event.listens_for(engine, "begin")
    def begin(connection: sa.Connection) -> None:
        connection.exec_driver_sql("BEGIN")

    return engine
