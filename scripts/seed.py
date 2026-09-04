"""Seed local reference data: supplier rows, integrations, and a user per role.

    python -m scripts.seed

Idempotent — safe to re-run. Never seeds real credentials.
"""

from __future__ import annotations

import asyncio

from sqlalchemy import select

from backend.auth.models import Role
from backend.auth.security import hash_password
from backend.core.config import settings
from database.models import Supplier, SupplierIntegration, User
from database.session import SessionLocal
from integrations.base.models import SupplierSource
from integrations.myrealtrip.adapter import MyRealTripMockAdapter
from integrations.sharevalue.adapter import ShareValueAirMockAdapter
from integrations.travelshop.adapter import TravelShopMockAdapter

_ADAPTERS = {
    SupplierSource.TRAVELSHOP: (TravelShopMockAdapter(), "TravelShop"),
    SupplierSource.MYREALTRIP: (MyRealTripMockAdapter(), "MyRealTrip"),
    SupplierSource.SHAREVALUE: (ShareValueAirMockAdapter(), "ShareValue Air"),
}


async def _seed() -> None:
    async with SessionLocal() as s:
        for source, (adapter, name) in _ADAPTERS.items():
            if not await s.scalar(select(Supplier).where(Supplier.source == source.value)):
                s.add(
                    Supplier(
                        source=source.value,
                        name=name,
                        enabled=settings.is_source_enabled(source),
                        capabilities=adapter.capabilities.model_dump(),
                        commercial_terms={"note": "TODO: record per spec §33 before live"},
                    )
                )
            for env in ("sandbox", "production"):
                exists = await s.scalar(
                    select(SupplierIntegration).where(
                        SupplierIntegration.source == source.value,
                        SupplierIntegration.environment == env,
                    )
                )
                if not exists:
                    s.add(
                        SupplierIntegration(
                            source=source.value,
                            environment=env,
                            auth_type="api_key",
                            credential_reference=f"secret://{source.value}/{env}",
                            enabled=False,
                            capabilities=adapter.capabilities.model_dump(),
                        )
                    )

        for role in Role:
            email = f"{role.value.lower()}@ccube.local"
            if not await s.scalar(select(User).where(User.email == email)):
                s.add(
                    User(
                        email=email,
                        hashed_password=hash_password("changeme-local"),
                        full_name=f"Local {role.value}",
                        role=role.value,
                    )
                )

        from backend.content.service import ContentService

        content_counts = await ContentService(session=s).seed()

        from backend.business.ops import OpsService

        templates = await OpsService(session=s).seed_default_templates()

        await s.commit()
    print(f"seed complete — content: {content_counts}, message templates: {templates}")


if __name__ == "__main__":
    asyncio.run(_seed())
