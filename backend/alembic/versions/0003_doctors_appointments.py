"""Doctor availability, appointments and consultations.

Revision ID: 0003_doctors_appointments
Revises: 0002_diagnosis_tables
Create Date: 2026-09-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_doctors_appointments"
down_revision: str | None = "0002_diagnosis_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AVAILABILITY_TYPES = ("in_person", "online", "both")
CONSULT_TYPES = ("in_person", "online")
STATUSES = ("pending", "confirmed", "cancelled", "completed", "no_show")


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "doctor_availability",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "doctor_id",
            sa.Integer(),
            sa.ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("weekday", sa.SmallInteger(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("slot_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column(
            "consult_type",
            sa.Enum(*AVAILABILITY_TYPES, name="availabilityconsulttype", native_enum=False),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("start_time < end_time", name="ck_availability_time_order"),
        sa.CheckConstraint("weekday >= 0 AND weekday <= 6", name="ck_availability_weekday"),
        sa.CheckConstraint("slot_minutes > 0", name="ck_availability_slot_minutes"),
        *_timestamps(),
    )
    op.create_index(
        "ix_doctor_availability_doctor_weekday", "doctor_availability", ["doctor_id", "weekday"]
    )

    op.create_table(
        "appointments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "patient_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "doctor_id",
            sa.Integer(),
            sa.ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "consult_type",
            sa.Enum(*CONSULT_TYPES, name="consulttype", native_enum=False),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(*STATUSES, name="appointmentstatus", native_enum=False),
            nullable=False,
        ),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("fee_at_booking", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column(
            "diagnosis_session_id",
            sa.String(length=36),
            sa.ForeignKey("diagnosis_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("video_room_name", sa.String(length=64), nullable=True),
        sa.UniqueConstraint("doctor_id", "scheduled_start", name="uq_appointment_doctor_slot"),
        *_timestamps(),
    )
    op.create_index("ix_appointments_doctor_start", "appointments", ["doctor_id", "scheduled_start"])
    op.create_index("ix_appointments_patient_status", "appointments", ["patient_id", "status"])

    op.create_table(
        "consultations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "appointment_id",
            sa.Integer(),
            sa.ForeignKey("appointments.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("doctor_notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )


def downgrade() -> None:
    op.drop_table("consultations")
    op.drop_index("ix_appointments_patient_status", table_name="appointments")
    op.drop_index("ix_appointments_doctor_start", table_name="appointments")
    op.drop_table("appointments")
    op.drop_index("ix_doctor_availability_doctor_weekday", table_name="doctor_availability")
    op.drop_table("doctor_availability")
