from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class ShareValueConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SHAREVALUE_", extra="ignore")

    base_url: str = "https://api.sharevalue.example/smartbooking"  # TODO: VERIFY_EXTERNAL_API
    api_key: str | None = None
    pcc: str | None = None  # GDS pseudo-city code — server-side secret only
    office_id: str | None = None
    timeout_seconds: float = 20.0
    supports_ticketing: bool = True  # TODO: VERIFY — depends on BSP/agent model
