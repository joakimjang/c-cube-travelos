"""C-Cube SITE / DMC — RFP, program, components, group block, participants,
supplier contracts, on-site tasks, post-trip report

Revision ID: 0005_site
Revises: 0004_business_ops
Create Date: 2026-09-04
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_site"
down_revision: str | None = "0004_business_ops"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON = sa.JSON()


def _common() -> list[sa.Column]:
    return [
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "site_rfps",
        *_common(),
        sa.Column("company_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("title", sa.String(256), nullable=False),
        sa.Column("objective", sa.String(20), nullable=False, server_default="INCENTIVE"),
        sa.Column("status", sa.String(16), nullable=False, server_default="NEW"),
        sa.Column("destination", sa.String(128), nullable=True),
        sa.Column("country", sa.String(64), nullable=True),
        sa.Column("pax", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("arrival_date", sa.Date(), nullable=True),
        sa.Column("departure_date", sa.Date(), nullable=True),
        sa.Column("budget_per_pax", sa.Numeric(12, 2), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("brief", sa.Text(), nullable=True),
        sa.Column("analysis", _JSON, nullable=True),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"],
            name="fk_site_rfps_company_id_companies", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_site_rfps_reference", "site_rfps", ["reference"], unique=True)
    op.create_index("ix_site_rfps_status", "site_rfps", ["status"], unique=False)

    op.create_table(
        "site_programs",
        *_common(),
        sa.Column("rfp_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(16), nullable=False, server_default="DRAFT"),
        sa.Column("narrative", sa.Text(), nullable=True),
        sa.Column("days", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("cost_total", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("price_total", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("margin_total", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("contract_signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["rfp_id"], ["site_rfps.id"],
            name="fk_site_programs_rfp_id_site_rfps", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_site_programs_reference", "site_programs", ["reference"], unique=True)

    op.create_table(
        "site_supplier_contracts",
        *_common(),
        sa.Column("program_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("supplier_name", sa.String(128), nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("total_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("deposit_due", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("balance_due", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("status", sa.String(12), nullable=False, server_default="DRAFT"),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["program_id"], ["site_programs.id"],
            name="fk_site_supplier_contracts_program_id_site_programs", ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_site_supplier_contracts_reference", "site_supplier_contracts", ["reference"], unique=True
    )

    op.create_table(
        "site_program_components",
        *_common(),
        sa.Column("program_id", sa.String(32), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("source", sa.String(32), nullable=False, server_default="direct"),
        sa.Column("product_id", sa.String(128), nullable=True),
        sa.Column("product_type", sa.String(24), nullable=True),
        sa.Column("pax", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("unit_cost", sa.Numeric(12, 2), nullable=True),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("margin", sa.Numeric(12, 2), nullable=True),
        sa.Column("commercial", _JSON, nullable=True),
        sa.Column("supplier_contract_id", sa.String(32), nullable=True),
        sa.Column("booking_reference", sa.String(24), nullable=True),
        sa.ForeignKeyConstraint(
            ["program_id"], ["site_programs.id"],
            name="fk_site_program_components_program_id_site_programs", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["supplier_contract_id"], ["site_supplier_contracts.id"],
            name="fk_site_program_components_supplier_contract_id_site_supplier_contracts",
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        "ix_site_program_components_category", "site_program_components", ["category"], unique=False
    )

    op.create_table(
        "site_group_blocks",
        *_common(),
        sa.Column("program_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("detail", _JSON, nullable=True),
        sa.Column("held", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(
            ["program_id"], ["site_programs.id"],
            name="fk_site_group_blocks_program_id_site_programs", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_site_group_blocks_reference", "site_group_blocks", ["reference"], unique=True)

    op.create_table(
        "site_group_participants",
        *_common(),
        sa.Column("program_id", sa.String(32), nullable=False),
        sa.Column("full_name", sa.String(128), nullable=False),
        sa.Column("role", sa.String(12), nullable=False, server_default="DELEGATE"),
        sa.Column("room_type", sa.String(24), nullable=True),
        sa.Column("room_share_with", sa.String(128), nullable=True),
        sa.Column("flight_in", sa.String(64), nullable=True),
        sa.Column("flight_out", sa.String(64), nullable=True),
        sa.Column("dietary", sa.String(64), nullable=True),
        sa.Column("passport_name", sa.String(128), nullable=True),
        sa.Column("emergency_contact", sa.String(128), nullable=True),
        sa.Column("notes", sa.String(256), nullable=True),
        sa.ForeignKeyConstraint(
            ["program_id"], ["site_programs.id"],
            name="fk_site_group_participants_program_id_site_programs", ondelete="CASCADE",
        ),
    )

    op.create_table(
        "site_onsite_tasks",
        *_common(),
        sa.Column("program_id", sa.String(32), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("at", sa.String(8), nullable=True),
        sa.Column("title", sa.String(256), nullable=False),
        sa.Column("category", sa.String(16), nullable=False, server_default="LOGISTICS"),
        sa.Column("owner", sa.String(64), nullable=True),
        sa.Column("status", sa.String(8), nullable=False, server_default="TODO"),
        sa.ForeignKeyConstraint(
            ["program_id"], ["site_programs.id"],
            name="fk_site_onsite_tasks_program_id_site_programs", ondelete="CASCADE",
        ),
    )

    op.create_table(
        "site_posttrip_reports",
        *_common(),
        sa.Column("program_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("budget", _JSON, nullable=True),
        sa.Column("objectives_result", _JSON, nullable=True),
        sa.Column("nps", sa.Numeric(4, 1), nullable=True),
        sa.Column("status", sa.String(8), nullable=False, server_default="DRAFT"),
        sa.UniqueConstraint("program_id", name="uq_site_posttrip_reports_program_id"),
        sa.ForeignKeyConstraint(
            ["program_id"], ["site_programs.id"],
            name="fk_site_posttrip_reports_program_id_site_programs", ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_site_posttrip_reports_reference", "site_posttrip_reports", ["reference"], unique=True
    )


def downgrade() -> None:
    for table in (
        "site_posttrip_reports",
        "site_onsite_tasks",
        "site_group_participants",
        "site_group_blocks",
        "site_program_components",
        "site_supplier_contracts",
        "site_programs",
        "site_rfps",
    ):
        op.drop_table(table)
