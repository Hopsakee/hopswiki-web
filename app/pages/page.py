"""One wiki page: the text, then where to go next."""

from __future__ import annotations

from fasthtml.common import (
    A, Article, Aside, Details, Div, FastHTML, H1, H2, Li, Nav, NotStr, P, Section,
    Span, Summary, Time, Ul, to_xml,
)
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import HTMLResponse

from app.components.cards import nice_date, page_card, tag_link, type_label
from app.components.cover import cover
from app.components.layout import render_page
from app.components.markdown import Heading, render_wiki_markdown
from app.components.original import original_line
from app.config import Settings
from app.related import related_pages
from app.wiki import WikiPage, WikiStore

_WORDS_PER_MINUTE = 220
_SECTIONS_FROM = 4


def _minutes(page: WikiPage) -> int:
    return max(1, round(len(page.content.split()) / _WORDS_PER_MINUTE))


def _side(page: WikiPage, headings: list[Heading]) -> Aside:
    """Keeps type and title in view while reading, with the sections below."""
    items = [h for h in headings if h.level == 2]
    return Aside(
        Div(
            A(type_label(page), Span(page.title, cls="side-title"), href="#main", cls="side-page"),
            Nav(Ul(*(Li(A(h.text, href=f"#{h.anchor}")) for h in items)),
                aria_label="Sections") if len(items) >= _SECTIONS_FROM else None,
        ),
        id="side", cls="side at-top",
    )


def _linked_from(page: WikiPage, store: WikiStore) -> Details | None:
    pages = [store.get_page(*store.resolve_slug(s)) for s in page.backlinks]
    if not pages:
        return None
    pages.sort(key=lambda p: p._title_lower)
    return Details(
        Summary(f"Linked from {len(pages)} {'page' if len(pages) == 1 else 'pages'}"),
        Ul(*(Li(A(p.title, href=p.url, data_preview=True)) for p in pages)),
        cls="more",
    )


def _sources(page: WikiPage, store: WikiStore) -> Details | None:
    if not page.sources:
        return None
    items = []
    for name in map(str, page.sources):
        found = store.resolve_slug(name)
        target = store.get_page(*found) if found else None
        items.append(Li(A(target.title, href=target.url, data_preview=True) if target
                        else Span(name, cls="file")))
    return Details(Summary(f"Based on {len(items)} {'source' if len(items) == 1 else 'sources'}"),
                   Ul(*items), cls="more")


def register(app: FastHTML, store: WikiStore, settings: Settings) -> None:

    @app.get("/wiki/{folder}/{slug}")
    def wiki_page(request: Request, folder: str, slug: str) -> HTMLResponse:
        page = store.get_page(folder, slug)
        if page is None:
            raise HTTPException(404)
        body = render_wiki_markdown(page.content, store, page.title)
        related = related_pages(page, store)
        return render_page(
            request, page.title,
            Div(
                _side(page, body.headings),
                Div(cover(page), cls="page-cover") if page.type == "source" else None,
                Article(
                    Div(type_label(page), Span(f"{_minutes(page)} min read"),
                        Span("Updated ", Time(nice_date(page.updated), datetime=page.updated)) if page.updated else None,
                        cls="meta"),
                    H1(page.title),
                    original_line(page),
                    Div(NotStr(body.html), cls="prose"),
                    Div(*(tag_link(t) for t in page.tags), cls="tags") if page.tags else None,
                    cls="reading",
                ),
                cls="article",
            ),
            Section(
                H2("Read next"),
                Div(*(page_card(p) for p in related), cls="cards"),
                cls="next",
            ) if related else None,
            Div(_linked_from(page, store), _sources(page, store), cls="next details"),
            default_dark=settings.dark_mode,
        )

    @app.get("/preview/{folder}/{slug}")
    def preview(folder: str, slug: str) -> HTMLResponse:
        page = store.get_page(folder, slug)
        if page is None:
            return HTMLResponse("", status_code=404)
        return HTMLResponse(to_xml((type_label(page), P(page.title, cls="preview-title"),
                                    P(page.snippet))))
