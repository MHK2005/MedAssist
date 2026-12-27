"""stored_files: file bytes in the database for hosts without a persistent disk

Revision ID: 0008_stored_files
Revises: 0007_doctor_onboarding
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0008_stored_files"
down_revision: str | None = "0007_doctor_onboarding"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stored_files",
        sa.Column("key", sa.String(200), primary_key=True),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("stored_files")
