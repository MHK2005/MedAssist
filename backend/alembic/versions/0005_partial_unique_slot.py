"""Cancelled appointments free their slot.

The original unique constraint on (doctor_id, scheduled_start) also counted
cancelled and missed appointments, so a cancelled slot could never be booked
again. Replace it with a partial unique index over the statuses that still
hold a slot.

Revision ID: 0005_partial_unique_slot
Revises: 0004_medical_records
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_partial_unique_slot"
down_revision: str | None = "0004_medical_records"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACTIVE = "status IN ('pending', 'confirmed', 'completed')"


def upgrade() -> None:
    # batch mode so SQLite can drop a constraint (it rebuilds the table).
    with op.batch_alter_table("appointments") as batch:
        batch.drop_constraint("uq_appointment_doctor_slot", type_="unique")
    op.create_index(
        "uq_appointment_active_slot",
        "appointments",
        ["doctor_id", "scheduled_start"],
        unique=True,
        sqlite_where=sa.text(ACTIVE),
        postgresql_where=sa.text(ACTIVE),
    )


def downgrade() -> None:
    op.drop_index("uq_appointment_active_slot", table_name="appointments")
    with op.batch_alter_table("appointments") as batch:
        batch.create_unique_constraint(
            "uq_appointment_doctor_slot", ["doctor_id", "scheduled_start"]
        )
