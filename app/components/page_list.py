"""Sortable, filterable list of pages. All state lives in the URL."""

from __future__ import annotations

from collections import Counter
from urllib.parse import urlencode

from fasthtml.common import A, Details, Div, Form, Input, Label, Li, P, Span, Summary, Ul
from starlette.requests import Request

from app.components.cards import nice_date, type_label
from app.components.pagination import page_number, paginate, pagination_controls
from app.components.sorting import Sorting, SortOption, date_key
from app.wiki import WikiPage

PAGE_SORTS = {
    "name": SortOption("Name", lambda p: p._title_lower, "A to Z", "Z to A"),
    "updated": SortOption("Last updated", lambda p: date_key(p.updated),
                          "oldest first", "newest first", descending=True),
    "backlinks": SortOption("Links in", lambda p: len(p.backlinks),
                            "fewest first", "most first", descending=True),
    "outlinks": SortOption("Links out", lambda p: len(p.outlinks),
                           "fewest first", "most first", descending=True),
    "total_links": SortOption("All links", lambda p: len(p.backlinks) + len(p.outlinks),
                              "fewest first", "most first", descending=True),
}
_COMMON_TAGS = 40


def by_title(page: WikiPage) -> tuple[str, str]:
    """Order for ties. Two pages can share a title, so the URL decides last."""
    return page._title_lower, page.url


def _row(page: WikiPage, show_type: bool) -> Li:
    return Li(
        A(page.title, href=page.url, data_preview=True),
        Span(type_label(page) if show_type else None,
             Span(nice_date(page.updated)) if page.updated else None,
             Span(f"{len(page.backlinks)} in, {len(page.outlinks)} out"),
             cls="meta"),
    )


def page_list(request: Request, pages: list[WikiPage], *, show_type: bool = True) -> Div:
    params = request.query_params
    sorting = Sorting.from_request(request, PAGE_SORTS)
    tags = sorted({t.strip() for t in params.getlist("tag") if t.strip()})

    def url(*, sorting: Sorting = sorting, tags: list[str] = tags, page: int = 1) -> str:
        query = [*(("tag", t) for t in tags), *sorting.params()]
        if page > 1:
            query.append(("page", str(page)))
        return f"{request.url.path}?{urlencode(query)}" if query else request.url.path

    wanted = set(tags)
    found = [p for p in pages if wanted <= set(p.tags)]
    window = paginate(sorting.apply(found, by_title), page_number(params.get("page")))
    counts = Counter(t for p in found for t in set(p.tags) if t not in wanted)
    common = sorted(counts.items(), key=lambda c: (-c[1], c[0]))[:_COMMON_TAGS]

    return Div(
        sorting.bar(lambda s: url(sorting=s)),
        Div(
            Span("Tagged", cls="label"),
            *(A(t, Span(" ×", aria_hidden="true"), href=url(tags=[x for x in tags if x != t]),
                aria_label=f"Remove tag {t}", cls="tag active") for t in tags),
            cls="tags-active",
        ) if tags else None,
        Details(
            Summary("Filter by tag"),
            Div(*(A(t, Span(str(n)), href=url(tags=[*tags, t]), cls="tag") for t, n in common),
                cls="tags"),
            Form(
                *(Input(type="hidden", name="tag", value=t) for t in tags),
                *(Input(type="hidden", name=k, value=v) for k, v in sorting.params()),
                Label("Another tag", fr="tag-input"),
                Input(id="tag-input", name="tag", type="text", autocomplete="off", autocapitalize="off"),
                action=request.url.path, cls="tag-form",
            ),
            cls="more",
        ),
        P(window.summary("pages"), cls="count"),
        Ul(*(_row(p, show_type) for p in window.items), cls="rows") if window.items
        else P("No pages have all of these tags."),
        pagination_controls(window, lambda n: url(page=n)),
        cls="listing",
    )
