from __future__ import annotations

import pytest

from integrations.base import BaseSupplierAdapter, SupplierCapabilities
from integrations.base.errors import SupplierNotSupportedError
from integrations.base.models import SearchRequest, SupplierSource

pytestmark = pytest.mark.unit


def test_capabilities_supports() -> None:
    caps = SupplierCapabilities(search=True, pricing=True)
    assert caps.supports("search")
    assert not caps.supports("booking")
    assert not caps.supports("nonsense")


async def test_base_adapter_rejects_undeclared_capability() -> None:
    class Bare(BaseSupplierAdapter):
        source = SupplierSource.CCUBE_INTERNAL
        capabilities = SupplierCapabilities()  # nothing declared

    adapter = Bare()
    with pytest.raises(SupplierNotSupportedError):
        await adapter.search(SearchRequest())


def test_base_adapter_requires_source() -> None:
    class NoSource(BaseSupplierAdapter):
        pass

    with pytest.raises(TypeError):
        NoSource()
