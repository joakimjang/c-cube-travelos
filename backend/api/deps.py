"""Shared FastAPI dependencies — wire services from the registry + DB session."""

from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.ai.journey_engine import JourneyEngine
from backend.booking.service import BookingService
from backend.content.service import ContentService
from backend.flights.service import FlightSearchService
from backend.pricing.service import PricingService
from backend.search.service import SearchService
from backend.suppliers.registry import SupplierRegistry, get_registry
from database.session import get_session


def registry_dep() -> SupplierRegistry:
    return get_registry()


def search_service(registry: SupplierRegistry = Depends(registry_dep)) -> SearchService:
    return SearchService(registry)


def pricing_service(registry: SupplierRegistry = Depends(registry_dep)) -> PricingService:
    return PricingService(registry)


def flight_service(registry: SupplierRegistry = Depends(registry_dep)) -> FlightSearchService:
    return FlightSearchService(registry)


def content_service(session: AsyncSession = Depends(get_session)) -> ContentService:
    return ContentService(session=session)


def journey_engine(
    search: SearchService = Depends(search_service),
    content: ContentService = Depends(content_service),
) -> JourneyEngine:
    return JourneyEngine(search, content)


async def booking_service(
    session: AsyncSession = Depends(get_session),
    registry: SupplierRegistry = Depends(registry_dep),
) -> AsyncIterator[BookingService]:
    yield BookingService(session, registry, PricingService(registry))
