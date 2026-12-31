"""products — commercial & legal classification layer

Revision ID: 0006_product_legal_classification
Revises: 0005_site
Create Date: 2026-12-31

Adds legal_classification / booking_mode / merchant_of_record / contract_model
to products, so a product's regulatory regime (여행업 vs 전문용역 등) and
commercial structure can be tracked per-row. legal_classification defaults to
UNDETERMINED — this migration does not assert a legal conclusion for any
existing product; that requires separate legal review.
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_product_legal_classification"
down_revision: str | None = "0005_site"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("legal_classification", sa.String(32), nullable=False, server_default="UNDETERMINED"),
    )
    op.add_column("products", sa.Column("booking_mode", sa.String(32), nullable=True))
    op.add_column("products", sa.Column("merchant_of_record", sa.String(32), nullable=True))
    op.add_column("products", sa.Column("contract_model", sa.String(32), nullable=True))


def downgrade() -> None:
    op.drop_column("products", "contract_model")
    op.drop_column("products", "merchant_of_record")
    op.drop_column("products", "booking_mode")
    op.drop_column("products", "legal_classification")
