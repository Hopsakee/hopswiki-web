"""Small shared pieces: type label, tag link, page card."""

from __future__ import annotations

from datetime import date
from urllib.parse import quote

from fasthtml.common import A, Article, Div, H3, P, Span

from app.components.cover import cover
from app.wiki import WikiPage


def nice_date(raw: str) -> str:
    """2026-05-10 becomes 10 May 2026; anything else stays as written."""
    try:
        d = date.fromisoformat(raw[:10])
    except ValueError:
        return raw
    return f"{d.day} {d:%b %Y}"


def type_label(page: WikiPage) -> Span:
    return Span(page.type, cls=f"type type-{page.type}")


def tag_link(tag: str) -> A:
    return A(tag, href=f"/pages?tag={quote(tag, safe='')}", cls="tag")


def page_card(page: WikiPage) -> Article:
    return Article(
        cover(page, thumb=True),
        Div(type_label(page),
            H3(A(page.title, href=page.url)),
            P(page.snippet) if page.snippet else None),
        cls="card",
    )
