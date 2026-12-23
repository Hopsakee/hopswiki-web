"""Which documents are in the wiki, how completely they were read, what waits."""

from __future__ import annotations

from urllib.parse import urlencode

from fasthtml.common import A, Div, FastHTML, H1, Li, Nav, P, Span, Ul
from starlette.requests import Request
from starlette.responses import HTMLResponse

from app.components.cards import nice_date
from app.components.layout import render_page
from app.components.pagination import page_number, paginate, pagination_controls
from app.components.sorting import Sorting, SortOption, date_key
from app.components.sync_status import sync_status_line
from app.config import Settings
from app.library import WaitingDocument
from app.wiki import WikiPage, WikiStore

_NAME = SortOption("Name", lambda d: d.title.lower(), "A to Z", "Z to A")
_WAITING_SORTS = {
    "added": SortOption("Added to Library", lambda d: date_key(d.added),
                        "oldest first", "newest first", descending=True),
    "name": _NAME,
}
_PAGE_SORTS = {
    "updated": SortOption("Last updated", lambda p: date_key(p.updated),
                          "oldest first", "newest first", descending=True),
    "name": _NAME,
}
_VIEWS = {
    "waiting": ("Waiting", "In the Library, but not in the wiki yet. The Librarian works through these at night."),
    "full": ("Read in full", "Read from start to end."),
    "partial": ("Read in part", "Something was left out; the reason is below each title."),
    "unknown": ("Not measured", "The wiki did not record how much was read. The reason, if known, is below each title."),
}


def _waiting_row(doc: WaitingDocument) -> Li:
    return Li(
        Span(doc.title, P(doc.folder.rsplit("/", 1)[-1], cls="note") if doc.folder else None),
        Span(Span(doc.kind) if doc.kind else None, Span(f"Added {nice_date(doc.added)}"), cls="meta"),
    )


def _page_row(page: WikiPage) -> Li:
    note = page.coverage_note if page.coverage != "full" else ""
    return Li(
        Span(A(page.title, href=page.url, data_preview=True), P(note, cls="note") if note else None),
        Span(Span(page.kind) if page.kind else None,
             Span(f"Updated {nice_date(page.updated)}") if page.updated else None, cls="meta"),
    )


def register(app: FastHTML, store: WikiStore, settings: Settings) -> None:

    @app.get("/library")
    def library_page(request: Request) -> HTMLResponse:
        library = store.library
        by_view: dict[str, list] = {view: [] for view in _VIEWS}
        for page in store.get_folder_pages("sources"):
            by_view[page.coverage].append(page)
        if library:
            by_view["waiting"] = library.waiting

        view = request.query_params.get("show", "")
        if view not in _VIEWS:
            view = "waiting"
        waiting = view == "waiting"
        sorting = Sorting.from_request(request, _WAITING_SORTS if waiting else _PAGE_SORTS)

        def url(view: str = view, sorting: Sorting | None = None, page: int = 1) -> str:
            query = [("show", view)] if view != "waiting" else []
            query += sorting.params() if sorting else []
            query += [("page", str(page))] if page > 1 else []
            return f"/library?{urlencode(query)}" if query else "/library"

        def tie(item: WikiPage | WaitingDocument) -> tuple[str, str]:
            return item.title.lower(), item.folder if waiting else item.slug

        window = paginate(sorting.apply(by_view[view], tie),
                          page_number(request.query_params.get("page")))
        if waiting and library is None:
            body = [P("The list of waiting documents is not available. "
                      "It arrives with the daily sync.")]
        elif not window.items:
            body = [P("Nothing here.")]
        else:
            body = [
                sorting.bar(lambda s: url(sorting=s)),
                P(window.summary("documents" if waiting else "pages"), cls="count"),
                Ul(*((_waiting_row if waiting else _page_row)(d) for d in window.items), cls="rows"),
                pagination_controls(window, lambda n: url(sorting=sorting, page=n)),
            ]
        return render_page(
            request, "Library",
            Div(
                H1("Library"),
                P(f"{library.documents} documents: {library.documents - len(library.waiting)} "
                  f"in the wiki, {len(library.waiting)} waiting.") if library else None,
                sync_status_line(library.made) if library else None,
                Nav(*(A(label, " ", Span("?" if v == "waiting" and library is None
                                        else str(len(by_view[v])), cls="number"),
                        href=url(view=v), aria_current="page" if v == view else None)
                      for v, (label, _) in _VIEWS.items()),
                    aria_label="Reading status", cls="views"),
                P(_VIEWS[view][1], cls="count"),
                Div(*body, cls="listing"),
                cls="wide",
            ),
            default_dark=settings.dark_mode,
        )
