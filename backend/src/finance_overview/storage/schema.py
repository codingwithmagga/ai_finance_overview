"""Create and change the tables of an opened database through Alembic."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from alembic.util import CommandError

from finance_overview.storage.errors import MigrationFailed, SchemaTooNew

MIGRATIONS = Path(__file__).resolve().parent / "migrations"


def upgrade_schema(engine: sa.Engine, revision: str = "head") -> None:
    """Bring the database to the newest schema, completely or not at all.

    An earlier revision is only for testing a migration on its own.
    """
    _migrate(engine, command.upgrade, revision)


def downgrade_schema(engine: sa.Engine, revision: str) -> None:
    """Revert migrations. Used to test them; the app only upgrades."""
    _migrate(engine, command.downgrade, revision)


def known_revisions() -> set[str]:
    """The revisions of the migrations that this app version brings."""
    scripts = ScriptDirectory.from_config(_config())
    return {script.revision for script in scripts.walk_revisions()}


def _config() -> Config:
    config = Config()
    # The option parser treats a percent sign as the start of a placeholder.
    config.set_main_option("script_location", str(MIGRATIONS).replace("%", "%%"))
    return config


def _migrate(
    engine: sa.Engine, run: Callable[[Config, str], None], revision: str
) -> None:
    config = _config()
    try:
        with (
            engine.connect() as connection,
            _foreign_keys_deferred(connection),
            connection.begin(),
        ):
            _refuse_unknown_revision(connection)
            config.attributes["connection"] = connection
            run(config, revision)
            _check_foreign_keys(connection)
    except (sa.exc.SQLAlchemyError, CommandError) as error:
        raise MigrationFailed from error


@contextmanager
def _foreign_keys_deferred(connection: sa.Connection) -> Iterator[None]:
    """Let a migration rebuild a table that others refer to.

    SQLite drops the old table while rebuilding, which would break or delete
    the rows that refer to it. The pragma has no effect inside a transaction,
    so it is set on the driver connection before one starts, and set back
    before the connection returns to the pool.
    """
    driver = connection.connection.dbapi_connection
    if driver is None:
        raise MigrationFailed
    driver.execute("PRAGMA foreign_keys = OFF")
    try:
        yield
    finally:
        driver.execute("PRAGMA foreign_keys = ON")


def _check_foreign_keys(connection: sa.Connection) -> None:
    if connection.exec_driver_sql("PRAGMA foreign_key_check").first() is not None:
        raise MigrationFailed


def _refuse_unknown_revision(connection: sa.Connection) -> None:
    current = MigrationContext.configure(connection).get_current_heads()
    if not known_revisions().issuperset(current):
        raise SchemaTooNew
