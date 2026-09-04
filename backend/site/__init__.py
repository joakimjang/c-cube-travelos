"""backend.site — C-Cube SITE / DMC (incentive + inbound) domain (spec §15).

Workflow: Corporate Client → RFP → objective analysis → AI program design →
Hotel / Transport / Event / Dining / Experience / Guide / VIP → quotation →
proposal → contract → group booking → operation / on-site → post-trip report.

Reuses the shared orchestration layer (SearchService / PricingService /
BookingService) and `OpsService` for the money ledger. The charter / group
block / passenger list shapes mirror ShareValue's 전세기·단체 module
(docs/supplier-analysis/synthesis.md §C3).
"""

from backend.site.service import SiteService

__all__ = ["SiteService"]
