from __future__ import annotations

from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.core.config import SupplierMode, settings
from backend.suppliers.registry import SupplierRegistry, reset_registry
from database.models import Base, User
from integrations.myrealtrip.adapter import MyRealTripMockAdapter
from integrations.sharevalue.adapter import ShareValueAirMockAdapter
from integrations.travelshop.adapter import TravelShopMockAdapter


@pytest.fixture(autouse=True)
def _enable_all_suppliers() -> Iterator[None]:
    """Every mock supplier on, mock mode — the foundation's test baseline."""
    prev = (
        settings.enable_travelshop,
        settings.enable_myrealtrip,
        settings.enable_sharevalue,
        settings.supplier_mode,
    )
    settings.enable_travelshop = True
    settings.enable_myrealtrip = True
    settings.enable_sharevalue = True
    settings.supplier_mode = SupplierMode.MOCK
    reset_registry(None)
    yield
    (
        settings.enable_travelshop,
        settings.enable_myrealtrip,
        settings.enable_sharevalue,
        settings.supplier_mode,
    ) = prev
    reset_registry(None)


@pytest.fixture
def mock_registry() -> SupplierRegistry:
    reg = SupplierRegistry()
    reg.register(TravelShopMockAdapter())
    reg.register(MyRealTripMockAdapter())
    reg.register(ShareValueAirMockAdapter())
    return reg


@pytest_asyncio.fixture
async def engine() -> AsyncIterator:
    eng = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def session_factory(engine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture
async def db_session(session_factory) -> AsyncIterator[AsyncSession]:
    async with session_factory() as s:
        yield s
        await s.commit()


@pytest_asyncio.fixture
async def client(session_factory, mock_registry) -> AsyncIterator[AsyncClient]:
    from backend.api.deps import registry_dep
    from backend.api.main import create_app
    from database.session import get_session

    app = create_app()

    async def _get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    app.dependency_overrides[get_session] = _get_session
    app.dependency_overrides[registry_dep] = lambda: mock_registry

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture
async def seed_user(session_factory) -> User:
    from backend.auth.security import hash_password

    async with session_factory() as s:
        user = User(
            email="agent@ccube.test",
            hashed_password=hash_password("s3cret-pass"),
            full_name="Test Agent",
            role="TRAVEL_AGENT",
        )
        s.add(user)
        await s.commit()
        await s.refresh(user)
        return user
