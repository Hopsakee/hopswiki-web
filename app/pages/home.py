"""Home: the state of the wiki, its five parts and what is new."""

from __future__ import annotations

from fasthtml.common import A, Div, FastHTML, H1, H2, P, Section, Span
from starlette.requests import Request
from starlette.responses import HTMLResponse

from app.components.cards import page_card
from app.components.layout import render_page
from app.components.page_list import PAGE_SORTS, by_title, page_list
from app.components.sorting import Sorting
from app.components.sync_status import sync_status_line
from app.config import Settings
from app.wiki import FOLDER_TO_TYPE, WIKI_FOLDERS, WikiStore

_NEW_SOURCES = 6
_ABOUT = {
    "entities": "People, organizations and tools",
    "concepts": "Ideas and recurring themes",
    "sources": "One summary per document",
    "comparisons": "Where sources disagree",
    "syntheses": "Arguments across sources",
}


def register(app: FastHTML, store: WikiStore, settings: Settings) -> None:

    @app.get("/")
    def home_page(request: Request) -> HTMLResponse:
        stats = store.get_stats()
        newest = Sorting(PAGE_SORTS, "updated", False).apply(
            store.get_folder_pages("sources"), by_title)
        return render_page(
            request, "Home",
            Div(
                H1("A personal wiki across three domains."),
                P(A(f"{stats.total_pages} pages", href="/pages"),
                  f", connected by {stats.total_links} links."),
                sync_status_line(store.last_synced),
                P("Waiting in the Library: ",
                  A(f"{len(store.library.waiting)} documents", href="/library")) if store.library else None,
                Div(*(A(Span(f.title(), cls=f"type type-{FOLDER_TO_TYPE[f]}"),
                        Span(str(stats.counts.get(f, 0)), cls="number"),
                        Span(_ABOUT[f], cls="about"), href=f"/wiki/{f}", cls="folder")
                      for f in WIKI_FOLDERS), cls="folders"),
                Section(
                    H2("Recently updated sources"),
                    Div(*(page_card(p) for p in newest[:_NEW_SOURCES]), cls="cards"),
                    P(A("All sources by date", href="/wiki/sources?sort=updated")),
                ) if newest else None,
                cls="wide home",
            ),
            default_dark=settings.dark_mode,
        )

    @app.get("/pages")
    def all_pages(request: Request) -> HTMLResponse:
        return render_page(
            request, "All pages",
            Div(H1("All pages"), page_list(request, store.get_all_pages()), cls="wide"),
            default_dark=settings.dark_mode,
        )
