from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class MyRealTripConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="MYREALTRIP_", extra="ignore")

    base_url: str = "https://partner-api.myrealtrip.example"  # TODO: VERIFY_EXTERNAL_API
    partner_token: str | None = None
    partner_id: str | None = None
    timeout_seconds: float = 15.0
    # air is deep-link only until contractually confirmed (spec §2.2)
    air_bookable: bool = False
