"""Declared capabilities for a supplier adapter.

"Not every supplier is required to support every method. Capabilities must be
explicitly declared." (Section 5)

Services consult this before dispatching so a missing capability is a routing
decision, not a runtime crash.
"""

from __future__ import annotations

from pydantic import BaseModel


class SupplierCapabilities(BaseModel):
    model_config = {"frozen": True}

    search: bool = False
    content: bool = False
    availability: bool = False
    pricing: bool = False
    booking: bool = False
    cancellation: bool = False
    modification: bool = False
    refund: bool = False
    webhook: bool = False

    def supports(self, capability: str) -> bool:
        return bool(getattr(self, capability, False))
