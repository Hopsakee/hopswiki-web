"""The types of sources, grouped: the wiki itself uses many names for them."""

from __future__ import annotations

UNKNOWN = "unknown"

# Name in the URL -> (label, the kinds that belong to it).
SOURCE_TYPES: dict[str, tuple[str, frozenset[str]]] = {
    "book": ("Books", frozenset({"book", "booklet"})),
    "podcast": ("Podcasts", frozenset({"podcast"})),
    "video": ("Videos", frozenset({"youtube", "video"})),
    "article": ("Articles", frozenset({"article", "web article", "webpage", "essay", "blog post"})),
    "paper": ("Papers", frozenset({"research paper", "paper"})),
    "document": ("Documents", frozenset({"document", "report", "lecture notes"})),
    "notes": ("Notes", frozenset({"note", "notes", "personal annotations"})),
    UNKNOWN: ("Unknown", frozenset()),
}

_TYPE_OF = {kind: name for name, (_, kinds) in SOURCE_TYPES.items() for kind in kinds}


def source_type(kind: str) -> str:
    """New names end up in "unknown", so no source ever drops out of the filter."""
    return _TYPE_OF.get(kind.lower(), UNKNOWN)
