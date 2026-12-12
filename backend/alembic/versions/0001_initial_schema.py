"""initial panoptes schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-12 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("username", sa.String(length=120), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="CITIZEN"),
        sa.Column("state", sa.String(length=100), nullable=False, server_default="Delhi"),
        sa.Column("district", sa.String(length=100), nullable=False, server_default="New Delhi"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "compliance_rules",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("rule_key", sa.String(length=64), nullable=False),
        sa.Column("rule_reference", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), nullable=True, server_default=sa.true()),
        sa.Column("category_applicability", sa.String(length=64), nullable=True, server_default="ALL"),
        sa.Column("default_error_code", sa.String(length=64), nullable=False),
        sa.Column("penalty_reference", sa.String(length=255), nullable=True),
    )
    op.create_index("ix_compliance_rules_id", "compliance_rules", ["id"])
    op.create_index("ix_compliance_rules_rule_key", "compliance_rules", ["rule_key"], unique=True)

    op.create_table(
        "compliance_thresholds",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("min_area_sq_cm", sa.Float(), nullable=False),
        sa.Column("max_area_sq_cm", sa.Float(), nullable=False),
        sa.Column("min_font_height_mm", sa.Float(), nullable=False),
        sa.Column("rule_reference", sa.String(length=120), nullable=True, server_default="Rule 7, Table II"),
    )
    op.create_index("ix_compliance_thresholds_id", "compliance_thresholds", ["id"])

    op.create_table(
        "inspections",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=True),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_role", sa.String(length=32), nullable=True, server_default="CITIZEN"),
        sa.Column("user_identifier", sa.String(length=120), nullable=True, server_default="GUEST_CITIZEN"),
        sa.Column("state", sa.String(length=100), nullable=True, server_default="National Jurisdiction"),
        sa.Column("district", sa.String(length=100), nullable=True, server_default="General Division"),
        sa.Column("pincode", sa.String(length=16), nullable=True, server_default="110001"),
        sa.Column("commodity_category", sa.String(length=64), nullable=True, server_default="FOOD"),
        sa.Column("brand_name", sa.String(length=120), nullable=True, server_default="Packaged Commodity"),
        sa.Column("image_filename", sa.String(length=255), nullable=False),
        sa.Column("package_area_sq_cm", sa.Float(), nullable=True, server_default="100.0"),
        sa.Column("is_compliant", sa.Boolean(), nullable=True, server_default=sa.false()),
        sa.Column("compliance_status", sa.String(length=32), nullable=True, server_default="FAIL"),
        sa.Column("total_violations", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("extracted_text", sa.Text(), nullable=True, server_default=""),
        sa.Column("rule_verifications", sa.JSON(), nullable=True),
        sa.Column("detected_symbols", sa.JSON(), nullable=True),
        sa.Column("evidence_sha256", sa.String(length=64), nullable=True),
        sa.Column("pdf_report_path", sa.String(length=255), nullable=True),
    )
    op.create_index("ix_inspections_id", "inspections", ["id"])
    op.create_index("ix_inspections_case_id", "inspections", ["case_id"])
    op.create_index("ix_inspections_owner_user_id", "inspections", ["owner_user_id"])
    op.create_index("ix_inspections_timestamp", "inspections", ["timestamp"])
    op.create_index("ix_inspections_user_role", "inspections", ["user_role"])
    op.create_index("ix_inspections_user_identifier", "inspections", ["user_identifier"])
    op.create_index("ix_inspections_commodity_category", "inspections", ["commodity_category"])
    op.create_index("ix_inspections_compliance_status", "inspections", ["compliance_status"])


def downgrade() -> None:
    op.drop_table("inspections")
    op.drop_table("compliance_thresholds")
    op.drop_table("compliance_rules")
    op.drop_table("users")
