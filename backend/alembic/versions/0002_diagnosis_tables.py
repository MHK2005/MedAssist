"""Diagnosis knowledge base and session tables.

Revision ID: 0002_diagnosis_tables
Revises: 0001_auth_tables
Create Date: 2026-09-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_diagnosis_tables"
down_revision: str | None = "0001_auth_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EVIDENCE_TYPES = ("binary", "categorical", "multi_choice")
SOURCES = ("demo", "ddxplus")
SESSION_STATUS = ("active", "completed", "escalated", "abandoned")
MESSAGE_ROLES = ("user", "assistant", "system")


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
        "symptoms",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("question_text", sa.String(length=300), nullable=False),
        sa.Column(
            "evidence_type",
            sa.Enum(*EVIDENCE_TYPES, name="evidencetype", native_enum=False),
            nullable=False,
        ),
        sa.Column("synonyms", sa.JSON(), nullable=False),
        sa.Column("is_antecedent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("parent_code", sa.String(length=80), nullable=True),
        sa.Column("is_red_flag", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("body_system", sa.String(length=60), nullable=True),
        sa.Column(
            "source", sa.Enum(*SOURCES, name="knowledgesource", native_enum=False), nullable=False
        ),
        *_timestamps(),
    )
    op.create_index("ix_symptoms_code", "symptoms", ["code"], unique=True)
    op.create_index("ix_symptoms_is_red_flag", "symptoms", ["is_red_flag"])

    op.create_table(
        "symptom_options",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "symptom_id",
            sa.Integer(),
            sa.ForeignKey("symptoms.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("value", sa.String(length=80), nullable=False),
        sa.Column("label", sa.String(length=160), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("symptom_id", "value", name="uq_symptom_option_value"),
    )
    op.create_index("ix_symptom_options_symptom_id", "symptom_options", ["symptom_id"])

    op.create_table(
        "conditions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("specialty", sa.String(length=40), nullable=True),
        sa.Column("urgency_level", sa.SmallInteger(), nullable=False, server_default="1"),
        sa.Column("general_advice", sa.Text(), nullable=True),
        sa.Column(
            "source", sa.Enum(*SOURCES, name="knowledgesource", native_enum=False), nullable=False
        ),
        *_timestamps(),
    )
    op.create_index("ix_conditions_code", "conditions", ["code"], unique=True)

    op.create_table(
        "condition_symptoms",
        sa.Column(
            "condition_id",
            sa.Integer(),
            sa.ForeignKey("conditions.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "symptom_id",
            sa.Integer(),
            sa.ForeignKey("symptoms.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("weight", sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column("expected_value", sa.String(length=80), nullable=True),
    )

    op.create_table(
        "diagnosis_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "patient_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True
        ),
        sa.Column(
            "status",
            sa.Enum(*SESSION_STATUS, name="sessionstatus", native_enum=False),
            nullable=False,
        ),
        sa.Column("state", sa.JSON(), nullable=False),
        sa.Column("emergency_flagged", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("engine_type", sa.String(length=20), nullable=False),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_diagnosis_sessions_patient_id", "diagnosis_sessions", ["patient_id"])

    op.create_table(
        "diagnosis_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(length=36),
            sa.ForeignKey("diagnosis_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "role", sa.Enum(*MESSAGE_ROLES, name="messagerole", native_enum=False), nullable=False
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_diagnosis_messages_session_id", "diagnosis_messages", ["session_id"])

    op.create_table(
        "diagnosis_results",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "session_id",
            sa.String(length=36),
            sa.ForeignKey("diagnosis_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("model_version", sa.String(length=40), nullable=False),
        sa.Column("engine_type", sa.String(length=20), nullable=False),
        sa.Column("knowledge_base", sa.String(length=20), nullable=False),
        sa.Column("disclaimer_version", sa.String(length=10), nullable=False),
        sa.Column("general_advice", sa.Text(), nullable=False),
        sa.Column("warning_signs", sa.JSON(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index(
        "ix_diagnosis_results_session_id", "diagnosis_results", ["session_id"], unique=True
    )

    op.create_table(
        "diagnosis_result_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "result_id",
            sa.Integer(),
            sa.ForeignKey("diagnosis_results.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("condition_id", sa.Integer(), sa.ForeignKey("conditions.id"), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column("rank", sa.SmallInteger(), nullable=False),
        sa.Column("matched_symptom_codes", sa.JSON(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
    )
    op.create_index("ix_diagnosis_result_items_result_id", "diagnosis_result_items", ["result_id"])


def downgrade() -> None:
    op.drop_table("diagnosis_result_items")
    op.drop_table("diagnosis_results")
    op.drop_table("diagnosis_messages")
    op.drop_table("diagnosis_sessions")
    op.drop_table("condition_symptoms")
    op.drop_table("conditions")
    op.drop_table("symptom_options")
    op.drop_table("symptoms")
