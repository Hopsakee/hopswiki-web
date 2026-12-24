"""Sortable, filterable list of pages. All state lives in the URL."""

from __future__ import annotations

from collections import Counter
from urllib.parse import urlencode

from fasthtml.common import A, Div, Li, Nav, P, Span, Ul
from starlette.requests import Request

from app.components.cards import nice_date, type_label
from app.components.cover import cover
from app.components.pagination import page_number, paginate, pagination_controls
from app.components.sorting import Sorting, SortOption, date_key
from app.components.tag_filter import chosen_tags, tag_filter, with_tags
from app.source_types import SOURCE_TYPES, source_type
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


def by_title(page: WikiPage) -> tuple[str, str]:
    """Order for ties. Two pages can share a title, so the URL decides last."""
    return page._title_lower, page.url


def _row(page: WikiPage, show_type: bool) -> Li:
    return Li(
        # A list of one type: for sources that means every row has a cover.
        None if show_type else cover(page, thumb=True),
        A(page.title, href=page.url, data_preview=True),
        Span(type_label(page) if show_type else None,
             Span(nice_date(page.updated)) if page.updated else None,
             Span(f"{len(page.backlinks)} in, {len(page.outlinks)} out"),
             cls="meta"),
    )


def page_list(
    request: Request, pages: list[WikiPage], *, show_type: bool = True, by_source_type: bool = False,
) -> Div:
    params = request.query_params
    sorting = Sorting.from_request(request, PAGE_SORTS)
    tags = chosen_tags(request)
    kind = params.get("kind", "") if by_source_type else ""
    if kind not in SOURCE_TYPES:
        kind = ""

    def kept(kind: str) -> list[tuple[str, str]]:
        return [("kind", kind)] if kind else []

    def url(*, sorting: Sorting = sorting, tags: list[str] = tags,
            kind: str = kind, page: int = 1) -> str:
        query = [*kept(kind), *(("tag", t) for t in tags), *sorting.params()]
        if page > 1:
            query.append(("page", str(page)))
        return f"{request.url.path}?{urlencode(query)}" if query else request.url.path

    found = with_tags(pages, tags)
    types = None
    if by_source_type:
        exist = {source_type(p.kind) for p in pages}
        counts = Counter(source_type(p.kind) for p in found)
        types = Nav(
            *(A(label, " ", Span(str(n), cls="number"), href=url(kind=k),
                aria_current="true" if k == kind else None)
              for k, label, n in [("", "All", len(found)),
                                  *((k, label, counts[k]) for k, (label, _) in SOURCE_TYPES.items() if k in exist)]),
            aria_label="Type of source", cls="views",
        )
        if kind:
            found = [p for p in found if source_type(p.kind) == kind]
    window = paginate(sorting.apply(found, by_title), page_number(params.get("page")))

    return Div(
        types,
        sorting.bar(lambda s: url(sorting=s)),
        *tag_filter(request.url.path, tags, found, lambda ts: url(tags=ts), [*kept(kind), *sorting.params()]),
        P(window.summary("pages"), cls="count"),
        Ul(*(_row(p, show_type) for p in window.items), cls="rows") if window.items
        else P("Nothing found with these filters."),
        pagination_controls(window, lambda n: url(page=n)),
        cls="listing",
    )
