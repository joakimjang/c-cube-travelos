"""backend.business — C-Cube Business (B2B) domain.

Workflow (spec §14): Request → AI analysis → Search → Quote → Proposal →
Approval → Booking → (Payment) → Operation → Settlement.

Module surface mirrors ShareValue Smart BM — see
`docs/supplier-analysis/synthesis.md` §C2.
"""

from backend.business.service import BusinessService

__all__ = ["BusinessService"]
