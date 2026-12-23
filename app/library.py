"""The list of Library documents without a wiki page, made by library-list.py."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

# Sent along with the pages by sync-wiki.sh.
LIBRARY_FILE = ".library.json"


@dataclass(slots=True, frozen=True)
class WaitingDocument:
    title: str
    kind: str
    folder: str
    added: str


@dataclass(slots=True, frozen=True)
class LibraryList:
    made: datetime
    documents: int
    waiting: list[WaitingDocument]


def nice_kind(raw: object) -> str:
    """One spelling: web-article, webarticle and "web article" are the same."""
    kind = str(raw or "").strip().lower().replace("-", " ").replace("_", " ")
    return {"webarticle": "web article", "youtube": "YouTube"}.get(kind, kind)


def read_library_list(wiki_path: Path) -> LibraryList | None:
    """None when unknown: no list (local dev), or one we cannot read."""
    path = wiki_path / LIBRARY_FILE
    if not path.is_file():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        made = datetime.fromisoformat(raw["made"])
        if made.tzinfo is None:
            raise ValueError("no time zone in 'made'")
        return LibraryList(
            made=made,
            documents=int(raw["documents"]),
            waiting=[
                WaitingDocument(
                    title=str(d["title"]), kind=nice_kind(d["kind"]),
                    folder=str(d["folder"]), added=str(d["added"]),
                )
                for d in raw["waiting"]
            ],
        )
    except (OSError, ValueError, KeyError, TypeError) as e:
        logger.warning("Unreadable library list %s: %r", path, e)
        return None
