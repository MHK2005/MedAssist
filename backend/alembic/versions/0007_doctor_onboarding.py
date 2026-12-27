"""Doctor onboarding: statuses, verification checks, audit, notifications, tokens, reviews.

Revision ID: 0007_doctor_onboarding
Revises: 0006_doctor_applications
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_doctor_onboarding"
down_revision: str | None = "0006_doctor_applications"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES = ("pending", "under_review", "info_required", "verified", "rejected",
            "active", "suspended", "expired")


def _enum(name, *values):
    return sa.Enum(*values, name=name, native_enum=False)


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True))

    with op.batch_alter_table("doctor_profiles") as batch:
        # The status column gets longer values ("info_required").
        batch.alter_column(
            "application_status",
            existing_type=sa.String(length=12),
            type_=_enum("applicationstatus", *STATUSES),
            existing_nullable=False,
            existing_server_default="pending",
        )
        batch.add_column(sa.Column("public_id", sa.String(length=16), nullable=True))
        batch.add_column(sa.Column("postgraduate_qualifications", sa.Text(), nullable=True))
        batch.add_column(sa.Column("additional_certifications", sa.Text(), nullable=True))
        batch.add_column(sa.Column("additional_specialties", sa.String(length=200), nullable=True))
        batch.add_column(sa.Column("previous_affiliations", sa.Text(), nullable=True))
        batch.add_column(sa.Column("consultation_type", sa.String(length=12), nullable=True))
        batch.add_column(sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("consent_given_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("pmdc_valid_until", sa.Date(), nullable=True))
        batch.add_column(sa.Column("reverify_reason", sa.Text(), nullable=True))
        batch.create_unique_constraint("uq_doctor_profiles_public_id", ["public_id"])

    # Give every existing doctor an ID, derived from the account id.
    connection = op.get_bind()
    for (user_id,) in connection.execute(sa.text("SELECT user_id FROM doctor_profiles")).fetchall():
        connection.execute(
            sa.text("UPDATE doctor_profiles SET public_id = :pid WHERE user_id = :uid"),
            {"pid": f"MA-{user_id:06d}", "uid": user_id},
        )

    op.create_table(
        "doctor_verification_checks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("doctor_id", sa.Integer(),
                  sa.ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("checked_by_id", sa.Integer(),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("registration_status",
                  _enum("pmdcregistrationstatus", "valid", "expired", "suspended", "invalid",
                        "not_checked"), nullable=False),
        sa.Column("official_name", sa.String(length=160), nullable=True),
        sa.Column("official_qualifications", sa.Text(), nullable=True),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("name_match", sa.Boolean(), nullable=False),
        sa.Column("qualifications_confirmed", sa.Boolean(), nullable=False),
        sa.Column("specialty_confirmed", sa.Boolean(), nullable=False),
        sa.Column("identity_reviewed", sa.Boolean(), nullable=False),
        sa.Column("evidence_reference", sa.String(length=300), nullable=True),
        sa.Column("evidence_note", sa.Text(), nullable=True),
        sa.Column("result", _enum("checkresult", "passed", "failed", "inconclusive"),
                  nullable=False),
        sa.Column("problems", sa.Text(), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_doctor_verification_checks_doctor_id",
                    "doctor_verification_checks", ["doctor_id"])

    op.create_table(
        "doctor_audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("doctor_id", sa.Integer(),
                  sa.ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("admin_id", sa.Integer(),
                  sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor", sa.String(length=10), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("previous_status", sa.String(length=20), nullable=True),
        sa.Column("new_status", sa.String(length=20), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_doctor_audit_logs_doctor_id", "doctor_audit_logs", ["doctor_id"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("link", sa.String(length=200), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])

    op.create_table(
        "auth_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("purpose", _enum("tokenpurpose", "email_verify", "password_reset", "phone_otp"),
                  nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
    )
    op.create_index("ix_auth_tokens_user_id", "auth_tokens", ["user_id"])
    op.create_index("ix_auth_tokens_token_hash", "auth_tokens", ["token_hash"])

    op.create_table(
        "doctor_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("doctor_id", sa.Integer(),
                  sa.ForeignKey("doctor_profiles.user_id", ondelete="CASCADE"), nullable=False),
        sa.Column("patient_id", sa.Integer(),
                  sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("appointment_id", sa.Integer(),
                  sa.ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.String(length=600), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.func.now()),
        sa.UniqueConstraint("appointment_id", name="uq_review_appointment"),
    )
    op.create_index("ix_doctor_reviews_doctor_id", "doctor_reviews", ["doctor_id"])


def downgrade() -> None:
    op.drop_table("doctor_reviews")
    op.drop_table("auth_tokens")
    op.drop_table("notifications")
    op.drop_table("doctor_audit_logs")
    op.drop_table("doctor_verification_checks")
    with op.batch_alter_table("doctor_profiles") as batch:
        batch.drop_constraint("uq_doctor_profiles_public_id", type_="unique")
        for column in ("reverify_reason", "pmdc_valid_until", "consent_given_at", "submitted_at",
                       "consultation_type", "previous_affiliations", "additional_specialties",
                       "additional_certifications", "postgraduate_qualifications", "public_id"):
            batch.drop_column(column)
    with op.batch_alter_table("users") as batch:
        batch.drop_column("phone_verified_at")
        batch.drop_column("email_verified_at")
