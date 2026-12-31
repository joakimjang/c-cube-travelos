"""Runtime configuration. Everything comes from env / `.env` (see `.env.example`).

Secrets are read here only as *references*; real supplier credentials are
resolved through a secret manager at `live` time and are intentionally not
wired in the foundation (Section 30 item 21, Rule 9).
"""

from __future__ import annotations

from enum import Enum
from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from integrations.base.models import SupplierSource


class SupplierMode(str, Enum):
    MOCK = "mock"
    LIVE = "live"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CCUBE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "local"
    debug: bool = True
    log_level: str = "INFO"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    jwt_secret: str = "dev-only-insecure-change-me-min-32-bytes-long"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 60

    database_url: str = "postgresql+asyncpg://ccube:ccube@localhost:5432/ccube"
    redis_url: str | None = None

    # ---- supplier feature flags (Rule 8) -------------------------------- #
    enable_travelshop: bool = False
    enable_myrealtrip: bool = False
    enable_sharevalue: bool = False
    supplier_mode: SupplierMode = SupplierMode.MOCK

    # default markup / fees for the commercial layer when no rule matches
    default_markup_pct: float = 12.0
    default_service_fee: float = 0.0

    @model_validator(mode="after")
    def _validate_production_security(self) -> Settings:
        # Fail closed: only a recognized local/dev/test env may run with debug on or the
        # default secret. A typo'd or unset CCUBE_ENV on a real deployment used to read as
        # "local" and silently skip this check — now it's treated as production-like instead.
        if self.env.strip().lower() not in {"local", "dev", "development", "test"}:
            if self.debug:
                raise ValueError("CCUBE_DEBUG must be false outside local/dev/test environments")
            if len(self.jwt_secret) < 32 or self.jwt_secret.startswith("dev-only-insecure"):
                raise ValueError(
                    "CCUBE_JWT_SECRET must be a unique secret of at least 32 characters "
                    "outside local/dev/test environments"
                )
        return self

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_csv(cls, v: object) -> object:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @property
    def sync_database_url(self) -> str:
        """Alembic / sync tools want a non-async driver."""
        return self.database_url.replace("+asyncpg", "").replace("+aiosqlite", "")

    @property
    def enabled_sources(self) -> set[SupplierSource]:
        mapping = {
            SupplierSource.TRAVELSHOP: self.enable_travelshop,
            SupplierSource.MYREALTRIP: self.enable_myrealtrip,
            SupplierSource.SHAREVALUE: self.enable_sharevalue,
        }
        active = {src for src, on in mapping.items() if on}
        active.add(SupplierSource.CCUBE_INTERNAL)
        return active

    def is_source_enabled(self, source: SupplierSource) -> bool:
        return source in self.enabled_sources


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
