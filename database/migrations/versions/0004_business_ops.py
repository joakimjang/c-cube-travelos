"""C-Cube Business ops / back-office — change requests, inquiries, ledger,
documents, insurance, message templates (ShareValue Smart BM module groups)

Revision ID: 0004_business_ops
Revises: 0003_content
Create Date: 2026-09-04
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_business_ops"
down_revision: str | None = "0003_content"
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
    op.add_column("companies", sa.Column("white_label", _JSON, nullable=True))

    op.create_table(
        "change_requests",
        *_common(),
        sa.Column("proposal_id", sa.String(32), nullable=False),
        sa.Column("quote_item_id", sa.String(32), nullable=True),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="REQUESTED"),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("price_delta", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("priced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["proposal_id"], ["proposals.id"],
            name="fk_change_requests_proposal_id_proposals", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["quote_item_id"], ["quote_items.id"],
            name="fk_change_requests_quote_item_id_quote_items", ondelete="SET NULL",
        ),
    )
    op.create_index("ix_change_requests_reference", "change_requests", ["reference"], unique=True)
    op.create_index("ix_change_requests_status", "change_requests", ["status"], unique=False)

    op.create_table(
        "inquiries",
        *_common(),
        sa.Column("company_id", sa.String(32), nullable=False),
        sa.Column("request_id", sa.String(32), nullable=True),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("subject", sa.String(256), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="OPEN"),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"],
            name="fk_inquiries_company_id_companies", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"], ["travel_requests.id"],
            name="fk_inquiries_request_id_travel_requests", ondelete="SET NULL",
        ),
    )
    op.create_index("ix_inquiries_reference", "inquiries", ["reference"], unique=True)
    op.create_index("ix_inquiries_status", "inquiries", ["status"], unique=False)

    op.create_table(
        "ledger_entries",
        *_common(),
        sa.Column("company_id", sa.String(32), nullable=False),
        sa.Column("proposal_id", sa.String(32), nullable=True),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("direction", sa.String(3), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("method", sa.String(16), nullable=False, server_default="PG_CARD"),
        sa.Column("status", sa.String(12), nullable=False, server_default="PENDING"),
        sa.Column("settled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("memo", sa.String(256), nullable=True),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"],
            name="fk_ledger_entries_company_id_companies", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["proposal_id"], ["proposals.id"],
            name="fk_ledger_entries_proposal_id_proposals", ondelete="SET NULL",
        ),
    )
    op.create_index("ix_ledger_entries_reference", "ledger_entries", ["reference"], unique=True)
    op.create_index("ix_ledger_entries_kind", "ledger_entries", ["kind"], unique=False)
    op.create_index("ix_ledger_entries_status", "ledger_entries", ["status"], unique=False)

    op.create_table(
        "business_documents",
        *_common(),
        sa.Column("proposal_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("status", sa.String(12), nullable=False, server_default="DRAFT"),
        sa.Column("channel", sa.String(16), nullable=True),
        sa.Column("payload", _JSON, nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["proposal_id"], ["proposals.id"],
            name="fk_business_documents_proposal_id_proposals", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_business_documents_reference", "business_documents", ["reference"], unique=True)
    op.create_index("ix_business_documents_kind", "business_documents", ["kind"], unique=False)

    op.create_table(
        "insurance_enrolments",
        *_common(),
        sa.Column("proposal_id", sa.String(32), nullable=False),
        sa.Column("reference", sa.String(24), nullable=False),
        sa.Column("traveller_name", sa.String(128), nullable=False),
        sa.Column("plan", sa.String(32), nullable=False, server_default="STANDARD"),
        sa.Column("premium", sa.Numeric(10, 2), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("policy_no", sa.String(32), nullable=True),
        sa.Column("status", sa.String(12), nullable=False, server_default="ENROLLED"),
        sa.ForeignKeyConstraint(
            ["proposal_id"], ["proposals.id"],
            name="fk_insurance_enrolments_proposal_id_proposals", ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_insurance_enrolments_reference", "insurance_enrolments", ["reference"], unique=True
    )

    op.create_table(
        "message_templates",
        *_common(),
        sa.Column("company_id", sa.String(32), nullable=True),
        sa.Column("code", sa.String(48), nullable=False),
        sa.Column("channel", sa.String(16), nullable=False, server_default="EMAIL"),
        sa.Column("subject", sa.String(200), nullable=True),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"],
            name="fk_message_templates_company_id_companies", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_message_templates_code", "message_templates", ["code"], unique=False)


def downgrade() -> None:
    for table in (
        "message_templates",
        "insurance_enrolments",
        "business_documents",
        "ledger_entries",
        "inquiries",
        "change_requests",
    ):
        op.drop_table(table)
    op.drop_column("companies", "white_label")
