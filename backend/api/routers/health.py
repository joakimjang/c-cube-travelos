from __future__ import annotations

from fastapi import APIRouter

from backend.core.config import settings
from backend.suppliers.registry import get_registry

router = APIRouter(tags=["meta"])


@router.get("/health")
async def health() -> dict:
    registry = get_registry()
    return {
        "status": "ok",
        "env": settings.env,
        "supplier_mode": settings.supplier_mode.value,
        "suppliers": {
            s.value: {
                "enabled": True,
                "capabilities": registry.require(s).capabilities.model_dump(),
            }
            for s in registry.sources()
        },
        "feature_flags": {
            "travelshop": settings.enable_travelshop,
            "myrealtrip": settings.enable_myrealtrip,
            "sharevalue": settings.enable_sharevalue,
        },
    }
