"""POST /_reload: rebuild the wiki from disk and swap it in."""

from __future__ import annotations

import hmac
import logging
import threading
import time
from datetime import datetime, timezone

from fasthtml.common import FastHTML
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import Settings
from app.wiki import WikiStore

logger = logging.getLogger(__name__)


def _error(status: int, detail: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status, headers=headers)


def register(app: FastHTML, store: WikiStore, settings: Settings) -> None:
    token = settings.reload_token
    if token and len(token) < 16:
        logger.warning(
            "RELOAD_TOKEN is set but only %d chars; recommend ≥16 for adequate entropy", len(token)
        )
    min_interval = settings.reload_min_interval_s
    throttle_lock = threading.Lock()
    last_reload_at: float | None = None

    # A plain `def`: loading takes seconds, so it must run in a worker thread.
    @app.post("/_reload")
    def reload_endpoint(request: Request) -> JSONResponse:
        nonlocal last_reload_at
        client = request.client.host if request.client else "unknown"
        if not token:
            logger.warning("/_reload denied from %s — RELOAD_TOKEN not configured", client)
            return _error(503, "reload disabled: RELOAD_TOKEN unset")
        given = (request.headers.get("X-Reload-Token") or "").strip()
        if not hmac.compare_digest(given.encode(), token.encode()):
            logger.warning("/_reload denied from %s — bad or missing X-Reload-Token", client)
            return _error(401, "unauthorized")
        # The lock makes check+set atomic: of several callers at once, one loads
        # and the rest get 429. A failed load counts too, so it is not hammered.
        with throttle_lock:
            now = time.monotonic()
            if last_reload_at is not None and now - last_reload_at < min_interval:
                wait = min_interval - (now - last_reload_at)
                logger.warning("/_reload throttled from %s — retry in %.0fs", client, wait)
                return _error(429, f"reload throttled: retry in {wait:.0f}s",
                              {"Retry-After": str(max(1, int(wait) + 1))})
            last_reload_at = now
        t0 = time.perf_counter()
        try:
            new_store = WikiStore(store.wiki_path)
            new_store.load()
        except Exception as exc:
            logger.exception("/_reload failed from %s — load() raised", client)
            return _error(500, f"reload failed: {exc.__class__.__name__}")
        old_count, new_count = len(store.pages), len(new_store.pages)
        # load() does not raise when the wiki folder is missing: it finds zero
        # pages. Keep the live wiki then, instead of blanking the site.
        if new_count == 0 and old_count > 0:
            logger.error("/_reload refused from %s — rebuilt store is empty (%d -> 0)",
                         client, old_count)
            return _error(500, "reload refused: rebuilt store is empty")
        store.replace_state_from(new_store)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        logger.info("/_reload ok from %s — pages %d->%d, %.0f ms",
                    client, old_count, new_count, elapsed_ms)
        return JSONResponse({
            "status": "ok",
            "pages": new_count,
            "delta": new_count - old_count,
            "elapsed_ms": round(elapsed_ms, 1),
            "loaded_at": datetime.now(timezone.utc).isoformat(),
        })
