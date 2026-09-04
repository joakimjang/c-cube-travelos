from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.api.deps import search_service
from backend.search.service import SearchService
from integrations.base.models import SearchRequest, SearchResponse

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=SearchResponse)
async def unified_search(
    request: SearchRequest, service: SearchService = Depends(search_service)
) -> SearchResponse:
    """Unified product search across every enabled supplier (Section 8).

    Returns canonical products with an indicative selling price. `partial=true`
    means at least one supplier failed and was skipped.
    """
    return await service.search(request)
