from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.errors import install_exception_handlers
from backend.api.middleware import CorrelationIdMiddleware
from backend.api.routers import (
    admin,
    auth,
    bookings,
    business,
    content,
    flights,
    health,
    journeys,
    products,
    search,
    site,
)
from backend.core.config import settings
from backend.core.logging import configure_logging, get_logger

log = get_logger("api")


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(
        title="C-Cube TravelOS API",
        version="0.1.0",
        summary="API aggregation & orchestration layer (Companion / Business / SITE-DMC)",
    )

    app.add_middleware(CorrelationIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    install_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(search.router)
    app.include_router(products.router)
    app.include_router(flights.router)
    app.include_router(journeys.router)
    app.include_router(bookings.router)
    app.include_router(content.router)
    app.include_router(admin.router)
    app.include_router(business.router)
    app.include_router(site.router)

    if settings.debug:
        # dev-only click-through console at GET /demo — not the Companion app
        from backend.api.dev.router import router as dev_router

        app.include_router(dev_router)
        log.info("dev_surfaces_enabled", paths=["/demo", "/companion"])

    log.info(
        "app_started",
        env=settings.env,
        supplier_mode=settings.supplier_mode.value,
        enabled=[s.value for s in settings.enabled_sources],
    )
    return app


app = create_app()
