"""Alembic environment. Uses the app's engine (credentials from .env), so no URL is stored in alembic.ini.

Safety: migrations are reviewed as SQL first (`alembic upgrade head --sql`) and applied only after approval.
"""

from alembic import context

from app.core.database import get_engine
from app.models import Base

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Prints SQL without connecting (`--sql`), for review."""
    context.configure(
        url="postgresql+psycopg://",
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with get_engine().connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
