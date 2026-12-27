"""Doctor applications: identity, qualifications, documents, review status.

Revision ID: 0006_doctor_applications
Revises: 0005_partial_unique_slot
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_doctor_applications"
down_revision: str | None = "0005_partial_unique_slot"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = ("pending", "under_review", "verified", "rejected", "active")
KINDS = (
    "cnic_front", "cnic_back", "pmdc_certificate", "degree", "profile_picture",
    "specialization_certificate", "experience_certificate",
)


def upgrade() -> None:
    with op.batch_alter_table("doctor_profiles") as batch:
        batch.add_column(sa.Column(
            "application_status",
            sa.Enum(*STATUSES, name="applicationstatus", native_enum=False),
            nullable=False, server_default="pending"))
        batch.add_column(sa.Column("rejection_reason", sa.Text(), nullable=True))
        batch.add_column(sa.Column("reviewed_by_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("cnic_encrypted", sa.Text(), nullable=True))
        batch.add_column(sa.Column("cnic_hash", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("cnic_last4", sa.String(length=4), nullable=True))
        batch.add_column(sa.Column("degree", sa.String(length=8), nullable=True))
        batch.add_column(sa.Column("university", sa.String(length=160), nullable=True))
        batch.add_column(sa.Column("graduation_year", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("hospital_name", sa.String(length=160), nullable=True))
        batch.add_column(sa.Column("clinic_address", sa.String(length=300), nullable=True))
        batch.add_column(sa.Column("languages", sa.String(length=160), nullable=True))
        batch.create_foreign_key(
            "fk_doctor_profiles_reviewed_by", "users", ["reviewed_by_id"], ["id"],
            ondelete="SET NULL")
        batch.create_unique_constraint("uq_doctor_profiles_cnic_hash", ["cnic_hash"])
        batch.create_index("ix_doctor_profiles_application_status", ["application_status"])

    # Doctors who were already verified stay public.
    op.execute("UPDATE doctor_profiles SET application_status = 'active' WHERE is_verified")

    op.create_table(
        "doctor_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("doctor_id", sa.Integer(),
                  sa.ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.Enum(*KINDS, name="documentkind", native_enum=False), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=80), nullable=False, unique=True),
        sa.Column("mime_type", sa.String(length=60), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.UniqueConstraint("doctor_id", "kind", name="uq_doctor_document_kind"),
    )
    op.create_index("ix_doctor_documents_doctor_id", "doctor_documents", ["doctor_id"])


def downgrade() -> None:
    op.drop_index("ix_doctor_documents_doctor_id", table_name="doctor_documents")
    op.drop_table("doctor_documents")
    with op.batch_alter_table("doctor_profiles") as batch:
        batch.drop_index("ix_doctor_profiles_application_status")
        batch.drop_constraint("uq_doctor_profiles_cnic_hash", type_="unique")
        batch.drop_constraint("fk_doctor_profiles_reviewed_by", type_="foreignkey")
        for column in ("languages", "clinic_address", "hospital_name", "graduation_year",
                       "university", "degree", "cnic_last4", "cnic_hash", "cnic_encrypted",
                       "reviewed_at", "reviewed_by_id", "rejection_reason",
                       "application_status"):
            batch.drop_column(column)
