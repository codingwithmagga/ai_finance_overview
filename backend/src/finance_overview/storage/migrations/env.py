"""Run migrations on the connection that storage.schema passes in.

There is no database URL: only the engine of storage.database knows how to open
the encrypted file.
"""

from alembic import context

from finance_overview.storage.models import Base

context.configure(
    connection=context.config.attributes["connection"],
    target_metadata=Base.metadata,
    # SQLite changes most things only by rebuilding the table.
    render_as_batch=True,
)

with context.begin_transaction():
    context.run_migrations()
