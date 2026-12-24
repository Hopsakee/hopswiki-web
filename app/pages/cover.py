"""The recolored cover of one source, as an image."""

from __future__ import annotations

from fasthtml.common import FastHTML
from starlette.exceptions import HTTPException
from starlette.responses import Response

from app.config import Settings
from app.wiki import WikiStore


def register(app: FastHTML, store: WikiStore, settings: Settings) -> None:

    @app.get("/cover/{slug}")
    def cover_image(slug: str) -> Response:
        page = store.get_page("sources", slug)
        if page is None or page.cover is None:
            raise HTTPException(404)
        # The address holds a version, so a changed cover has a new address.
        return Response(page.cover.data, media_type="image/webp",
                        headers={"Cache-Control": "private, max-age=31536000, immutable"})
