from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class TravelShopConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TRAVELSHOP_", extra="ignore")

    base_url: str = "https://sandbox.travelshop.example/api"  # TODO: VERIFY_EXTERNAL_API
    api_key: str | None = None
    api_secret: str | None = None
    partner_model: str = "wholesale"  # wholesale | direct  — TODO: VERIFY
    timeout_seconds: float = 15.0
    max_retries: int = 2
