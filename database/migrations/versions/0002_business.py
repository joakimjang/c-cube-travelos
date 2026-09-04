"""C-Cube Business (B2B) tables — companies, requests, quotes, quote_items, proposals

Revision ID: 0002_business
Revises: 0001_initial
Create Date: 2026-09-04
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_business"
down_revision: str | None = "0001_initial"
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
        "companies",
        *_common(),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("account_code", sa.String(32), nullable=True),
        sa.Column("contact_name", sa.String(128), nullable=True),
        sa.Column("contact_email", sa.String(256), nullable=True),
        sa.Column("commercial_terms", _JSON, nullable=True),
        sa.Column("fare_overrides", _JSON, nullable=True),
        sa.UniqueConstraint("account_code", name="uq_companies_account_code"),
    )
    op.create_index("ix_companies_name", "companies", ["name"], unique=False)

    op.create_table(
        "travel_requests",
        *_common(),
        sa.Column("company_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("title", sa.String(256), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="NEW"),
        sa.Column("destination", sa.String(128), nullable=True),
        sa.Column("country", sa.String(64), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("pax", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("brief", sa.Text(), nullable=True),
        sa.Column("analysis", _JSON, nullable=True),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"],
            name="fk_travel_requests_company_id_companies", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_travel_requests_reference", "travel_requests", ["reference"], unique=True)
    op.create_index("ix_travel_requests_status", "travel_requests", ["status"], unique=False)

    op.create_table(
        "quotes",
        *_common(),
        sa.Column("request_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(24), nullable=False, server_default="DRAFT"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("supplier_total", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("customer_total", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("margin_total", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["request_id"], ["travel_requests.id"],
            name="fk_quotes_request_id_travel_requests", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_quotes_reference", "quotes", ["reference"], unique=True)

    op.create_table(
        "quote_items",
        *_common(),
        sa.Column("quote_id", sa.String(32), nullable=False),
        sa.Column("day", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("product_id", sa.String(128), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("product_type", sa.String(24), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("supplier_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("customer_price", sa.Numeric(12, 2), nullable=True),
        sa.Column("margin", sa.Numeric(12, 2), nullable=True),
        sa.Column("commercial", _JSON, nullable=True),
        sa.Column("booking_reference", sa.String(24), nullable=True),
        sa.ForeignKeyConstraint(
            ["quote_id"], ["quotes.id"], name="fk_quote_items_quote_id_quotes", ondelete="CASCADE",
        ),
    )

    op.create_table(
        "proposals",
        *_common(),
        sa.Column("quote_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="DRAFT"),
        sa.Column("narrative", sa.Text(), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("quote_id", name="uq_proposals_quote_id"),
        sa.ForeignKeyConstraint(
            ["quote_id"], ["quotes.id"], name="fk_proposals_quote_id_quotes", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_proposals_reference", "proposals", ["reference"], unique=True)


def downgrade() -> None:
    for table in ("proposals", "quote_items", "quotes", "travel_requests", "companies"):
        op.drop_table(table)
