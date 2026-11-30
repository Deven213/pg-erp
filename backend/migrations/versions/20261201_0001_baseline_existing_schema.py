"""Baseline: the schema that already exists in Supabase (created by the v0.1.0 backend).

Revision ID: 0001
Revises:
Create Date: 2026-12-01

No changes. Adopting Alembic on the existing database means *stamping* this revision
(`alembic stamp 0001`, which only creates the alembic_version table) — do that only after approval.
The models in app/ match this schema exactly (scripts/inspect_db.py: "No differences found").
"""

from collections.abc import Sequence

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
