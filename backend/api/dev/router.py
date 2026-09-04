"""`GET /demo` — a throwaway click-through console for the TravelOS API.

This is a **developer scaffold**, NOT the C-Cube Companion app (spec §13). It is
mounted only when `CCUBE_DEBUG=true` and it calls the same public endpoints a
real client would. Nothing here is imported by the services layer.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import HTMLResponse

from backend.core.config import settings

router = APIRouter(tags=["dev"], include_in_schema=False)

_HERE = Path(__file__).resolve()
_CONSOLE_FILE = _HERE.parent / "console.html"
_CONSOLE_HTML = _CONSOLE_FILE.read_text(encoding="utf-8")
_COMPANION_FILE = _HERE.parents[3] / "apps" / "companion" / "index.html"
#: scaffolds change often during dev — never let a browser cache a stale build
_NO_CACHE = {"Cache-Control": "no-store"}


@router.get("/demo", response_class=HTMLResponse)
async def dev_console() -> HTMLResponse:
    # re-read on every request in debug so edits show without a restart
    body = _CONSOLE_FILE.read_text("utf-8") if settings.debug else _CONSOLE_HTML
    return HTMLResponse(body, headers=_NO_CACHE)


@router.get("/companion", response_class=HTMLResponse)
async def companion_v1() -> HTMLResponse:
    """Companion V1 UI (reconstructed from the design canvas) wired to the API.

    Developer scaffold, debug-only — the shipping Companion app is a separate
    codebase (spec §13). See `apps/companion/README.md`.
    """
    if not _COMPANION_FILE.is_file():  # e.g. running from an installed wheel
        raise HTTPException(status.HTTP_404_NOT_FOUND, "companion scaffold not available")
    return HTMLResponse(_COMPANION_FILE.read_text(encoding="utf-8"), headers=_NO_CACHE)
