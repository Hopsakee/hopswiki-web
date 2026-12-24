"""The file name of the original in the Library, with a button to copy it."""

from __future__ import annotations

import re

from fasthtml.common import Button, Code, Div, Span

from app.wiki import WikiPage

# Files the Library keeps next to an original.
_BESIDE = re.compile(r"_(?:text|meta|notes|wisdom)\.md$|_cover\.\w+$", re.IGNORECASE)
_TEXT = re.compile(r"_text\.md$", re.IGNORECASE)
_IMAGE = re.compile(r"\.(?:jpe?g|png|gif|svg|webp)$", re.IGNORECASE)


def original_files(sources: list[str]) -> tuple[str, list[str]]:
    """(label, file names). Podcasts and videos have no original, only a text."""
    # Some older pages list a full path.
    names = list(dict.fromkeys(str(s).replace("\\", "/").rsplit("/", 1)[-1] for s in sources))
    originals = [n for n in names if "." in n and not _BESIDE.search(n)]
    if originals:
        # Pictures next to a document were taken from it.
        return "Original", [n for n in originals if not _IMAGE.search(n)] or originals
    return "Text file", [n for n in names if _TEXT.search(n)]


def original_line(page: WikiPage) -> Div | None:
    if page.type != "source":
        return None
    label, names = original_files(page.sources)
    if not names:
        return None
    return Div(
        Span(label, cls="label"),
        *(Span(Code(n),
               # Only works with JavaScript, so app.js makes it visible.
               Button("Copy", type="button", cls="quiet copy", hidden=True, aria_label=f"Copy file name {n}"),
               cls="file-name") for n in names),
        cls="original",
    )
