"""One of the five wiki folders as a list."""

from __future__ import annotations

from fasthtml.common import Div, FastHTML, H1
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import HTMLResponse

from app.components.layout import render_page
from app.components.page_list import page_list
from app.config import Settings
from app.wiki import WIKI_FOLDERS, WikiStore


def register(app: FastHTML, store: WikiStore, settings: Settings) -> None:

    @app.get("/wiki/{folder}")
    def folder_page(request: Request, folder: str) -> HTMLResponse:
        if folder not in WIKI_FOLDERS:
            raise HTTPException(404)
        return render_page(
            request, folder.title(),
            Div(H1(folder.title()),
                page_list(request, store.get_folder_pages(folder), show_type=False,
                          by_source_type=folder == "sources"), cls="wide"),
            default_dark=settings.dark_mode,
        )
