"""SQLAlchemy persistence models.

These are the *operational copy* C-Cube keeps (Section 25). The canonical
Pydantic models in `integrations.base.models` are the transport/domain shape;
these are storage. A mapper converts between them where needed.
"""

from database.models.base import Base
from database.models.booking import Booking, BookingEvent, BookingItem, BookingPassenger
from database.models.business import (
    ChangeRequest,
    Company,
    Document,
    Inquiry,
    InsuranceEnrolment,
    LedgerEntry,
    MessageTemplate,
    Proposal,
    Quote,
    QuoteItem,
    TravelRequest,
)
from database.models.content import DocentNoteRecord, LocalGuideRecord, PointOfInterestRecord
from database.models.idempotency import IdempotencyKey
from database.models.observability import ApiLog
from database.models.product import ProductRecord
from database.models.supplier import Supplier, SupplierIntegration
from database.models.user import User

__all__ = [
    "ApiLog",
    "Base",
    "Booking",
    "BookingEvent",
    "BookingItem",
    "BookingPassenger",
    "ChangeRequest",
    "Company",
    "DocentNoteRecord",
    "Document",
    "IdempotencyKey",
    "Inquiry",
    "InsuranceEnrolment",
    "LedgerEntry",
    "LocalGuideRecord",
    "MessageTemplate",
    "PointOfInterestRecord",
    "ProductRecord",
    "Proposal",
    "Quote",
    "QuoteItem",
    "Supplier",
    "SupplierIntegration",
    "TravelRequest",
    "User",
]
