"""Backups of the database, encrypted with a passphrase, and restoring them.

A backup is a SQLCipher 4 database that is keyed with a passphrase instead of
the key in the keyring, so that it can be restored without that key. SQLCipher
derives the key from the passphrase with a random salt and checks every page
with a MAC, so a wrong passphrase or a damaged file is noticed.
"""

import hashlib
import os
import re
import secrets
from contextlib import AbstractContextManager, nullcontext
from datetime import datetime
from pathlib import Path

import sqlalchemy as sa
from sqlcipher3 import dbapi2

from finance_overview.storage import keys
from finance_overview.storage.database import (
    APPLICATION_ID,
    LOCK_NAME,
    Claim,
    claim,
    create_engine,
    exclusive,
    load_key,
    make_private_file,
    refuse_link,
)
from finance_overview.storage.errors import (
    BackupUnreadable,
    NotABackup,
    SchemaTooNew,
    StorageError,
    UnfinishedWrite,
)
from finance_overview.storage.profiles import Profile
from finance_overview.storage.schema import known_revisions, upgrade_schema

PREVIOUS_SUFFIX = ".before-restore"
# Only files with such a name count as automatic backups and are ever deleted.
AUTOMATIC_NAME = re.compile(
    r"finanzuebersicht-auto-\d{4}-\d{2}-\d{2}T\d{6}Z\.backup", re.ASCII
)
# Files that SQLite leaves next to a database whose last write did not finish.
UNFINISHED_SUFFIXES = ("-journal", "-wal")


def create_backup(engine: sa.Engine, passphrase: str) -> bytes:
    """Return a backup of the committed data, taken in one read transaction."""
    proxied = engine.raw_connection()
    try:
        connection = proxied.driver_connection
        target = _temporary_file(_main_directory(connection), "backup")
        try:
            connection.execute(
                "ATTACH DATABASE ? AS backup KEY ?", (str(target), passphrase)
            )
            connection.execute("BEGIN")
            connection.execute("SELECT sqlcipher_export('backup')")
            connection.execute(f"PRAGMA backup.application_id = {APPLICATION_ID}")
            connection.execute("COMMIT")
            connection.execute("DETACH DATABASE backup")
            return target.read_bytes()
        finally:
            target.unlink(missing_ok=True)
    finally:
        # Never hand a connection with an attached backup back to the pool.
        proxied.invalidate()


def write_backup_file(
    engine: sa.Engine, passphrase: str, folder: Path, taken_at: datetime
) -> Path:
    """Write a checked backup into the folder, under a name with its UTC time.

    The file only gets its name once it is complete and has passed the checks
    of a restore, so a half-written or damaged file never looks like a backup.
    """
    target = folder / f"finanzuebersicht-auto-{taken_at:%Y-%m-%dT%H%M%SZ}.backup"
    partial = folder / f".finanzuebersicht-auto-{secrets.token_hex(8)}.partial"
    make_private_file(partial)
    try:
        with partial.open("wb") as file:
            file.write(create_backup(engine, passphrase))
            file.flush()
            os.fsync(file.fileno())
        verify_backup(partial, passphrase)
        os.replace(partial, target)
        _sync(folder)
    finally:
        partial.unlink(missing_ok=True)
    return target


def automatic_backups(folder: Path) -> list[Path]:
    """The automatic backups in a folder, oldest first; nothing else."""
    return sorted(
        entry
        for entry in folder.iterdir()
        if AUTOMATIC_NAME.fullmatch(entry.name)
        and entry.is_file()
        and not entry.is_symlink()
    )


def rotate_backups(folder: Path, keep: int) -> None:
    """Delete the oldest automatic backups beyond the newest `keep`."""
    for old in automatic_backups(folder)[:-keep]:
        old.unlink()


def verify_backup(source: Path, passphrase: str) -> None:
    """Raise unless the backup passes every check of a restore."""
    _open_backup(source, passphrase).close()


def data_fingerprint(engine: sa.Engine, *, ignored_setting: str) -> str:
    """A digest of all stored data, to tell whether anything changed.

    The setting that records the automatic backups is left out: writing it
    does not change the data that a backup holds.
    """
    digest = hashlib.sha256()
    with engine.connect() as connection:
        tables = connection.exec_driver_sql(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).scalars()
        for table in list(tables):
            digest.update(repr(table).encode())
            # The names come from the schema, not from user input.
            query = f'SELECT * FROM "{table}" ORDER BY rowid'  # noqa: S608
            for row in connection.exec_driver_sql(query):
                if table == "settings" and row[0] == ignored_setting:
                    continue
                digest.update(repr(tuple(row)).encode())
    return digest.hexdigest()


def restore_backup(
    profile: Profile,
    key_store: keys.KeyStore,
    source: Path,
    passphrase: str,
    *,
    claimed: Claim | None = None,
) -> None:
    """Replace the data of a profile with a backup, completely or not at all.

    The backup is checked before anything changes. The data it replaces is
    kept next to the database (see previous_database). A missing key is
    created, as on a new computer or after losing the keyring. Without a
    claim from the caller, the restore claims the data itself.
    """
    database = profile.database
    with _use_alone(profile, claimed), exclusive(database.parent / LOCK_NAME):
        refuse_link(database)
        if any(_sibling(database, s).exists() for s in UNFINISHED_SUFFIXES):
            raise UnfinishedWrite
        backup = _open_backup(source, passphrase)
        try:
            key = load_key(profile, key_store, may_create=True)
            restored = _temporary_file(database.parent, "restore")
            try:
                _export(backup, restored, key)
                engine = create_engine(restored, key)
                try:
                    upgrade_schema(engine)
                finally:
                    engine.dispose()
                _sync(restored)
                _keep_previous(database)
                os.replace(restored, database)
                _sync(database.parent)
            finally:
                restored.unlink(missing_ok=True)
        finally:
            backup.close()


def _use_alone(
    profile: Profile, claimed: Claim | None
) -> AbstractContextManager[object]:
    if claimed is None:
        return claim(profile)
    if not claimed.held or claimed.directory != profile.database.parent:
        raise ValueError("the claim does not cover the data of this profile")
    return nullcontext()


def previous_database(profile: Profile) -> Path:
    """Where the data that the last restore replaced is kept."""
    return _sibling(profile.database, PREVIOUS_SUFFIX)


def _open_backup(source: Path, passphrase: str) -> dbapi2.Connection:
    """Attach a backup read-only as `source`, after checking it completely."""
    if not source.is_file() or source.stat().st_size == 0:
        raise BackupUnreadable
    # A database in memory, so that the passphrase is bound as a parameter and
    # never becomes part of a statement.
    connection = dbapi2.connect(":memory:", uri=True, isolation_level=None)
    try:
        connection.execute("PRAGMA cipher_log_level = NONE")
        connection.execute(
            "ATTACH DATABASE ? AS source KEY ?",
            (f"{source.resolve().as_uri()}?mode=ro", passphrase),
        )
        _check_backup(connection)
    except dbapi2.DatabaseError as error:
        connection.close()
        raise BackupUnreadable from error
    except StorageError:
        connection.close()
        raise
    return connection


def _check_backup(connection: dbapi2.Connection) -> None:
    # Fails first if the passphrase is wrong or the header is damaged.
    connection.execute("SELECT count(*) FROM source.sqlite_master").fetchone()
    if connection.execute("PRAGMA source.cipher_integrity_check").fetchall():
        raise BackupUnreadable
    if connection.execute("PRAGMA source.integrity_check").fetchall() != [("ok",)]:
        raise BackupUnreadable
    if connection.execute("PRAGMA source.foreign_key_check").fetchall():
        raise BackupUnreadable
    (application_id,) = connection.execute("PRAGMA source.application_id").fetchone()
    has_version = connection.execute(
        "SELECT count(*) FROM source.sqlite_master "
        "WHERE type = 'table' AND name = 'alembic_version'"
    ).fetchone() == (1,)
    if application_id != APPLICATION_ID or not has_version:
        raise NotABackup
    revisions = {
        row[0]
        for row in connection.execute("SELECT version_num FROM source.alembic_version")
    }
    if not revisions:
        raise NotABackup
    if not known_revisions().issuperset(revisions):
        raise SchemaTooNew


def _export(backup: dbapi2.Connection, target: Path, key: str) -> None:
    # The key was checked against keys.KEY_PATTERN by load_key.
    backup.execute("ATTACH DATABASE ? AS target KEY ?", (str(target), f"x'{key}'"))
    backup.execute("BEGIN")
    backup.execute("SELECT sqlcipher_export('target', 'source')")
    backup.execute(f"PRAGMA target.application_id = {APPLICATION_ID}")
    backup.execute("COMMIT")
    backup.execute("DETACH DATABASE target")


def _keep_previous(database: Path) -> None:
    """Keep the current data under another name, as a second link to the file."""
    if not database.exists():
        return
    previous = _sibling(database, PREVIOUS_SUFFIX)
    previous.unlink(missing_ok=True)
    os.link(database, previous)


def _main_directory(connection: dbapi2.Connection) -> Path:
    for _, name, file in connection.execute("PRAGMA database_list"):
        if name == "main":
            return Path(file).parent
    raise StorageError


def _temporary_file(directory: Path, purpose: str) -> Path:
    # In the private data directory, never in a shared temporary directory.
    path = directory / f".{purpose}-{secrets.token_hex(8)}.tmp"
    make_private_file(path)
    return path


def _sibling(path: Path, suffix: str) -> Path:
    return path.with_name(path.name + suffix)


def _sync(path: Path) -> None:
    """Make sure a file or a directory entry reached the disk."""
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
