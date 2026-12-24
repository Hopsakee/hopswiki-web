"""The cover of a source: its own one, or one drawn from title, author and type."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Callable
from random import Random
from urllib.parse import quote

from fasthtml.common import Div, Img, NotStr, Span

from app.wiki import WikiPage

_LOOKS = {
    "book": "book", "booklet": "book", "podcast": "podcast", "YouTube": "video", "video": "video",
    "research paper": "paper", "document": "document", "report": "document", "lecture notes": "document",
}


def _podcast(r: Random) -> str:
    bars = []
    for i in range(25):
        height = r.uniform(14, 150) * (1 - abs(i - 12) / 17)
        bars.append(f'<rect class="{"hi" if r.random() < .2 else "mid"}" x="{i * 12 + 2}" '
                    f'y="{110 - height / 2:.1f}" width="6" height="{height:.1f}"/>')
    return "".join(bars)


def _video(r: Random) -> str:
    x, y = r.uniform(-20, 30), r.uniform(5, 30)
    frames = "".join(f'<rect class="line" x="{x + i * 16:.1f}" y="{y + i * 11:.1f}" width="210" height="120"/>'
                     for i in range(6))
    return f'{frames}<path class="hi" d="M{x + 165:.1f} {y + 88:.1f}l46 27l-46 27z"/>'


def _paper(r: Random) -> str:
    cx, cy, size = r.uniform(60, 240), r.uniform(40, 170), r.uniform(5, 8)
    dots = []
    for x in range(10, 300, 20):
        for y in range(10, 220, 20):
            away = math.dist((x, y), (cx, cy))
            dots.append(f'<circle class="{"hi" if away < 38 else "mid"}" cx="{x}" cy="{y}" '
                        f'r="{max(1.2, size - away / 24):.1f}"/>')
    return "".join(dots)


def _document(r: Random) -> str:
    chosen, waves = r.randrange(9), []
    for i in range(9):
        shift, height = r.uniform(0, 1), r.uniform(5, 11)
        points = "L".join(f"{x} {24 + i * 22 + height * math.sin(x / 48 + shift + i * .35):.1f}"
                          for x in range(0, 301, 15))
        waves.append(f'<path class="line{" hi-line" if i == chosen else ""}" d="M{points}"/>')
    return "".join(waves)


def _book(r: Random) -> str:
    x, spines = 0.0, []
    while x < 300:
        width, height = r.uniform(12, 34), r.uniform(110, 205)
        spines.append(f'<rect class="{r.choice(("mid", "mid", "low", "low", "hi"))}" x="{x:.1f}" '
                      f'y="{220 - height:.1f}" width="{width - 3:.1f}" height="{height:.1f}"/>')
        x += width
    return "".join(spines)


def _article(r: Random) -> str:
    chosen = r.randrange(12)
    return "".join(
        f'<rect class="{"hi" if i == chosen else "mid"}" x="18" y="{16 + i * 17}" '
        f'width="{r.uniform(60, 140) if i % 4 == 3 else r.uniform(150, 264):.0f}" height="6"/>'
        for i in range(12))


_PATTERNS: dict[str, Callable[[Random], str]] = {
    "book": _book, "podcast": _podcast, "video": _video, "paper": _paper,
    "document": _document, "article": _article,
}


def _pattern(look: str, slug: str) -> str:
    """Different for every source, but always the same for one source."""
    r = Random(hashlib.sha256(slug.encode()).digest())
    return ('<svg viewBox="0 0 300 220" preserveAspectRatio="xMidYMid slice">'
            f"{_PATTERNS[look](r)}</svg>")


def cover_title(raw: str) -> tuple[str, str]:
    """(title, subtitle), without episode number in front or "(author, year)" behind."""
    text = re.sub(r"^(#\d+|\d+[.:](?=\s))\s*[-–:]?\s*", "", raw.strip())
    text = re.sub(r"\s*\((?!Part|Deel)[^()]*\)$", "", text) or raw
    title, _, subtitle = text.partition(": ")
    return (title, subtitle) if len(title) > 5 else (text, "")


def _byline(authors: list[str]) -> str:
    return f"{authors[0]} and {len(authors) - 1} others" if len(authors) > 2 else " & ".join(authors)


def _title_size(title: str) -> str:
    if len(title) > 55 or max(map(len, title.split()), default=0) > 12:
        return "small"
    return "medium" if len(title) > 18 else "large"


def cover(page: WikiPage, *, thumb: bool = False) -> Img | Div | None:
    """Only sources have one. Decoration: the title is always next to it."""
    if page.type != "source":
        return None
    size = " thumb" if thumb else ""
    if page.cover:
        return Img(src=f"/cover/{quote(page.slug, safe='')}?v={page.cover.version}", alt="",
                   width=page.cover.width, height=page.cover.height,
                   loading="lazy" if thumb else None, cls=f"cover{size}")
    look = _LOOKS.get(page.kind, "article")
    title, subtitle = cover_title(page.full_title)
    return Div(
        Div(NotStr(_pattern(look, page.slug)), cls="pattern"),
        None if thumb else Div(
            Span(page.kind, cls="cover-kind"),
            Span(title, cls=f"cover-title {_title_size(title)}"),
            Span(subtitle, cls="cover-subtitle") if subtitle else None,
            Span(_byline(page.authors), cls="cover-author"),
            cls="cover-text",
        ),
        cls=f"cover drawn {look}{size}", aria_hidden="true",
    )
