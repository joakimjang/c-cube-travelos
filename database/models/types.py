"""Portable column types: JSONB on Postgres, JSON on SQLite (used by tests)."""

from __future__ import annotations

from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB

JSONColumn = JSONB(none_as_null=True).with_variant(JSON(), "sqlite")
