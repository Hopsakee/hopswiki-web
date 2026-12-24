"""Shared page shell: head, header, navigation."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from fasthtml.common import (
    A, Body, Button, Div, Form, Head, Header, Html, Input, Label, Link, Main, Meta,
    Nav, Script, Span, Title, to_xml,
)
from starlette.requests import Request
from starlette.responses import HTMLResponse

from app.wiki import WIKI_FOLDERS

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
THEMES = ("dark", "light")


def asset(name: str) -> str:
    """URL that changes with the content, so browsers never keep an old version."""
    digest = sha256((STATIC_DIR / name).read_bytes()).hexdigest()[:10]
    return f"/static/{name}?v={digest}"


_CSS, _JS = asset("app.css"), asset("app.js")


def _header(path: str, query: str, keep: list[tuple[str, str]]) -> Header:
    def item(label: str, href: str) -> A:
        here = path == href or path.startswith(href + "/")
        return A(label, href=href, aria_current="page" if here else None)

    return Header(
        A("Hops", Span("wiki"), href="/", cls="wordmark"),
        Form(
            Label("Search the wiki", fr="q", cls="sr-only"),
            Input(id="q", name="q", type="search", value=query, autocomplete="off",
                  placeholder="Search the wiki"),
            *(Input(type="hidden", name=k, value=v) for k, v in keep),
            action="/search", role="search", cls="header-search",
        ),
        Nav(*(item(f.title(), f"/wiki/{f}") for f in WIKI_FOLDERS), item("All", "/pages"),
            item("Library", "/library"),
            item("Help", "/help"),
            aria_label="Main"),
        Button("Light", id="theme-toggle", type="button", cls="quiet"),
        cls="site-header",
    )


def render_page(
    request: Request, title: str, *content, query: str = "", 
    search_filters: list[tuple[str, str]] | None = None, status_code: int = 200,
    default_dark: bool = True,
) -> HTMLResponse:
    theme = request.cookies.get("theme")
    if theme not in THEMES:
        theme = "dark" if default_dark else "light"
    doc = Html(
        Head(
            Meta(charset="utf-8"),
            Meta(name="viewport", content="width=device-width, initial-scale=1"),
            Meta(name="robots", content="noindex"),
            Title(f"{title} — Hopswiki"),
            Link(rel="stylesheet", href=_CSS),
            Script(src=_JS, defer=True),
        ),
        Body(
            A("Skip to content", href="#main", cls="skip-link"),
            _header(request.url.path, query, search_filters or []),
            Main(*content, id="main"),
            Div(id="preview", role="tooltip", hidden=True),
        ),
        lang="en", data_theme=theme,
    )
    return HTMLResponse(to_xml(doc), status_code=status_code)
