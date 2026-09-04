"""Docent / 길라잡이 content tables — points_of_interest, docent_notes, local_guides

Revision ID: 0003_content
Revises: 0002_business
Create Date: 2026-09-04
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_content"
down_revision: str | None = "0002_business"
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
        "points_of_interest",
        *_common(),
        sa.Column("ref", sa.String(128), nullable=False),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("city", sa.String(128), nullable=False),
        sa.Column("country", sa.String(64), nullable=True),
        sa.Column("category", sa.String(24), nullable=False, server_default="OTHER"),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lon", sa.Float(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("payload", _JSON, nullable=True),
        sa.UniqueConstraint("ref", name="uq_points_of_interest_ref"),
    )
    op.create_index("ix_points_of_interest_ref", "points_of_interest", ["ref"], unique=True)
    op.create_index("ix_points_of_interest_city", "points_of_interest", ["city"], unique=False)

    op.create_table(
        "docent_notes",
        *_common(),
        sa.Column("poi_ref", sa.String(128), nullable=False),
        sa.Column("locale", sa.String(8), nullable=False, server_default="en"),
        sa.Column("headline", sa.String(512), nullable=False),
        sa.Column("audio_url", sa.String(1024), nullable=True),
        sa.Column("is_scaffold", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("payload", _JSON, nullable=True),
        sa.UniqueConstraint("poi_ref", "locale", name="uq_docent_notes_poi_ref"),
    )
    op.create_index("ix_docent_notes_poi_ref", "docent_notes", ["poi_ref"], unique=False)

    op.create_table(
        "local_guides",
        *_common(),
        sa.Column("city", sa.String(128), nullable=False),
        sa.Column("topic", sa.String(24), nullable=False),
        sa.Column("locale", sa.String(8), nullable=False, server_default="en"),
        sa.Column("is_scaffold", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("payload", _JSON, nullable=True),
        sa.UniqueConstraint("city", "topic", "locale", name="uq_local_guides_city"),
    )
    op.create_index("ix_local_guides_city", "local_guides", ["city"], unique=False)
    op.create_index("ix_local_guides_topic", "local_guides", ["topic"], unique=False)


def downgrade() -> None:
    for table in ("local_guides", "docent_notes", "points_of_interest"):
        op.drop_table(table)
