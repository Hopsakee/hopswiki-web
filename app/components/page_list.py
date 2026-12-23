"""Sortable, filterable list of pages. All state lives in the URL."""

from __future__ import annotations

from collections import Counter
from urllib.parse import urlencode

from fasthtml.common import A, Details, Div, Form, Input, Label, Li, P, Span, Summary, Ul
from starlette.requests import Request

from app.components.cards import nice_date, type_label
from app.components.pagination import page_number, paginate, pagination_controls
from app.wiki import WikiPage

SORT_OPTIONS = {
    "name": "Name",
    "updated": "Recently updated",
    "backlinks": "Most linked to",
    "outlinks": "Most links out",
    "total_links": "Most links in total",
}

# Every key ends in `p.slug` so the order is total. Two pages can share a title,
# and a tie that resolves differently would show an item twice, or not at all.
SORT_KEYS = {
    "name": lambda p: (p._title_lower, p.slug),
    "updated": lambda p: (_newest_first(p.updated), p._title_lower, p.slug),
    "backlinks": lambda p: (-len(p.backlinks), p._title_lower, p.slug),
    "outlinks": lambda p: (-len(p.outlinks), p._title_lower, p.slug),
    "total_links": lambda p: (
        -(len(p.backlinks) + len(p.outlinks)), p._title_lower, p.slug
    ),
}
_COMMON_TAGS = 40


def _newest_first(date: str) -> int:
    digits = date[:10].replace("-", "")
    return -int(digits) if digits.isascii() and digits.isdigit() else 0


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
    sort = params.get("sort", "name")
    if sort not in SORT_KEYS:
        sort = "name"
    tags = sorted({t.strip() for t in params.getlist("tag") if t.strip()})

    def url(*, sort: str = sort, tags: list[str] = tags, page: int = 1) -> str:
        query = [("tag", t) for t in tags]
        if sort != "name":
            query.append(("sort", sort))
        if page > 1:
            query.append(("page", str(page)))
        return f"{request.url.path}?{urlencode(query)}" if query else request.url.path

    wanted = set(tags)
    found = [p for p in pages if wanted <= set(p.tags)]
    window = paginate(sorted(found, key=SORT_KEYS[sort]), page_number(params.get("page")))
    counts = Counter(t for p in found for t in set(p.tags) if t not in wanted)
    common = sorted(counts.items(), key=lambda c: (-c[1], c[0]))[:_COMMON_TAGS]

    return Div(
        Div(
            Span("Sort by", cls="label"),
            *(A(label, href=url(sort=key), aria_current="true" if key == sort else None)
              for key, label in SORT_OPTIONS.items()),
            cls="sorts",
        ),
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
                Input(type="hidden", name="sort", value=sort) if sort != "name" else None,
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
