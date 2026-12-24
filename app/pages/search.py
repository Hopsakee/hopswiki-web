"""Search results. The search field itself sits in the header of every page."""

from __future__ import annotations

from urllib.parse import urlencode

from fasthtml.common import A, Div, FastHTML, H1, Li, P, Span, Ul
from starlette.requests import Request
from starlette.responses import HTMLResponse

from app.components.cards import nice_date, type_label
from app.components.layout import render_page
from app.components.pagination import page_number, paginate, pagination_controls
from app.components.tag_filter import chosen_tags, tag_filter
from app.config import Settings
from app.wiki import WikiPage, WikiStore

_MIN_LENGTH = 2


def _result(page: WikiPage) -> Li:
    return Li(
        Span(type_label(page),
             Span(f"Updated {nice_date(page.updated)}") if page.updated else None, cls="meta"),
        A(page.title, href=page.url), P(page.snippet),
    )


def register(app: FastHTML, store: WikiStore, settings: Settings) -> None:

    @app.get("/search")
    def search_page(request: Request) -> HTMLResponse:
        query = request.query_params.get("q", "").strip()
        tags = chosen_tags(request)

        def url(tags: list[str], page: int = 1) -> str:
            params = [("q", query), *(("tag", t) for t in tags)]
            return "/search?" + urlencode(params + ([("page", str(page))] if page > 1 else []))

        if len(query) < _MIN_LENGTH:
            results = [P("Type at least two letters in the search field above.")]
        else:
            found = store.search(query, tags)
            window = paginate(found.pages, page_number(request.query_params.get("page")))
            summary = window.summary("results")
            if window.items and not found.complete:
                summary = "No page has all these words. These come closest."
            results = [
                *tag_filter("/search", tags, found.pages, url, [("q", query)]),
                P(summary, cls="count"),
                Ul(*(_result(p) for p in window.items), cls="results") if window.items
                else P("Nothing found with these tags. Remove a tag or try other words." if tags
                       else "Nothing found. Try fewer or shorter words."),
                pagination_controls(window, lambda n: url(tags, n)),
            ]
        return render_page(
            request, f"Search: {query}" if query else "Search",
            # aria-live: results change while typing (see app.js).
            Div(H1("Search"), Div(*results, id="results", aria_live="polite", cls="listing"),
                cls="narrow"),
            query=query, tags=tags, default_dark=settings.dark_mode,
        )
