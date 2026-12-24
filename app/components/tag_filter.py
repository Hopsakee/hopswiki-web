"""Filter a list by tags, with the chosen tags in the URL (?tag=a&tag=b)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable

from fasthtml.common import A, Details, Div, Form, Input, Label, Span, Summary
from starlette.requests import Request

from app.wiki import WikiPage

_COMMON_TAGS = 40


def chosen_tags(request: Request) -> list[str]:
    return sorted({t.strip() for t in request.query_params.getlist("tag") if t.strip()})


def with_tags(pages: list[WikiPage], tags: list[str]) -> list[WikiPage]:
    """Pages that have every tag."""
    return [p for p in pages if set(tags) <= set(p.tags)] if tags else pages


def tag_filter(
    path: str, tags: list[str], pages: list[WikiPage], url: Callable[[list[str]], str],
    keep: list[tuple[str, str]],
) -> tuple[Div | None, Details]:
    """The chosen tags, and the tags that `pages` can be narrowed down by.

    `keep` is what else the URL must hold after typing another tag.
    """
    counts = Counter(t for p in pages for t in set(p.tags) if t not in tags)
    common = sorted(counts.items(), key=lambda c: (-c[1], c[0]))[:_COMMON_TAGS]
    chosen = Div(
        Span("Tagged", cls="label"),
        *(A(t, Span(" ×", aria_hidden="true"), href=url([x for x in tags if x != t]),
            aria_label=f"Remove tag {t}", cls="tag active") for t in tags),
        cls="tags-active",
    ) if tags else None
    more = Details(
        Summary("Filter by tag"),
        Div(*(A(t, Span(str(n)), href=url([*tags, t]), cls="tag") for t, n in common), cls="tags"),
        Form(
            *(Input(type="hidden", name=k, value=v) for k, v in [*(("tag", t) for t in tags), *keep]),
            Label("Another tag", fr="tag-input"),
            Input(id="tag-input", name="tag", type="text", autocomplete="off", autocapitalize="off"),
            action=path, cls="tag-form",
        ),
        cls="more",
    )
    return chosen, more
