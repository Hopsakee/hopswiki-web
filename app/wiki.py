"""Wiki data loading: scan folders, parse frontmatter, compute links."""

from __future__ import annotations

import logging
import re
import threading
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

import frontmatter

from app.covers import Cover, load_cover, prepare_covers
from app.library import LibraryList, nice_kind, read_library_list
from app.search import SearchResults, fold, search_pages

WIKI_FOLDERS = ("entities", "concepts", "sources", "comparisons", "syntheses")

# Written by sync-wiki.sh and sent along with the pages.
SYNC_STAMP = ".last-sync"

# [[slug]], [[slug|text]] and, inside tables, [[slug\|text]]. Not ![[embeds]].
WIKILINK_RE = re.compile(r"(?<!!)\[\[([^\]|\\]+)(?:\\?\|([^\]]+))?\]\]")
EMBED_RE = re.compile(r"!\[\[[^\]]*\]\]")
_COVER_RE = re.compile(r"!\[\[([^\]|\\]+_cover\.(?:jpe?g|png))", re.IGNORECASE)

_HEADING_RE = re.compile(r"^#+\s+.*$", re.MULTILINE)

TYPE_CONFIG: dict[str, dict[str, str]] = {
    "entity":     {"icon": "\U0001F464", "color": "#28a197"},
    "concept":    {"icon": "\U0001F4A1", "color": "#f46a25"},
    "source":     {"icon": "\U0001F4C4", "color": "#a285d1"},
    "comparison": {"icon": "\u2696\ufe0f", "color": "#801650"},
    "synthesis":  {"icon": "\U0001F9EC", "color": "#6bbce6"},
}

FOLDER_TO_TYPE = {
    "entities": "entity",
    "concepts": "concept",
    "sources": "source",
    "comparisons": "comparison",
    "syntheses": "synthesis",
}


def _make_snippet(content: str, max_len: int = 200) -> str:
    text = _HEADING_RE.sub("", EMBED_RE.sub("", content))
    text = WIKILINK_RE.sub(lambda m: m[2] or m[1].replace("-", " "), text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = " ".join(re.sub(r"[*`>#|]|^\s*[-+] |\[!\w+\]", "", text, flags=re.MULTILINE).split())
    return text[:max_len].rsplit(" ", 1)[0] + "…" if len(text) > max_len else text


def _block(meta: dict[str, object], name: str) -> dict[str, object]:
    block = meta.get(name)
    return block if isinstance(block, dict) else {}


def _authors(meta: dict[str, object]) -> list[str]:
    bibliography = _block(meta, "bibliography")
    authors = bibliography.get("authors") or []
    if not isinstance(authors, list):
        authors = [authors]
    return list(dict.fromkeys(str(a) for a in (bibliography.get("author"), *authors) if a))


@dataclass(slots=True)
class WikiPage:
    slug: str
    folder: str
    title: str
    type: str
    created: str
    updated: str
    tags: list[str]
    sources: list[str]
    content: str
    snippet: str = ""
    kind: str = ""  # book, podcast ...
    coverage: str = "unknown"  # full, partial or unknown: how much was read
    coverage_note: str = ""
    full_title: str = ""  # as printed on the original
    authors: list[str] = field(default_factory=list)
    cover: Cover | None = None  # only books that have a usable one
    outlinks: list[str] = field(default_factory=list)
    backlinks: list[str] = field(default_factory=list)
    _title_lower: str = ""
    # Prepared by app.search.fold(), so searching only has to compare text.
    search_title: str = ""
    search_meta: str = ""
    search_body: str = ""

    @property
    def url(self) -> str:
        return f"/wiki/{self.folder}/{self.slug}"


@dataclass(slots=True)
class WikiStats:
    total_pages: int = 0
    counts: dict[str, int] = field(default_factory=dict)
    total_links: int = 0


class WikiStore:
    """Loads and indexes all wiki pages from disk."""

    def __init__(self, wiki_path: Path) -> None:
        self.wiki_path = wiki_path
        self.pages: dict[str, WikiPage] = {}
        self._slug_to_folder: dict[str, str] = {}
        self._slug_by_lower: dict[str, str] = {}
        self._folder_pages: dict[str, list[WikiPage]] = {}
        self._all_pages: list[WikiPage] = []
        self._all_tags: list[str] = []
        self._tag_pages: dict[str, list[WikiPage]] = {}
        self._stats: WikiStats | None = None
        self.last_synced: datetime | None = None
        self.library: LibraryList | None = None
        self._swap_lock = threading.Lock()

    def replace_state_from(self, other: WikiStore) -> None:
        # Multi-attribute swap is single-bytecode-op per attribute under the
        # GIL, but a reader sequencing two getter calls across the swap may
        # observe a brief mixed state (μs). For the wiki's read profile
        # (humans browsing) this is near-zero risk; revisit if RPS rises.
        with self._swap_lock:
            self.pages = other.pages
            self._slug_to_folder = other._slug_to_folder
            self._slug_by_lower = other._slug_by_lower
            self._folder_pages = other._folder_pages
            self._all_pages = other._all_pages
            self._all_tags = other._all_tags
            self._tag_pages = other._tag_pages
            self._stats = other._stats
            self.last_synced = other.last_synced
            self.library = other.library

    def load(self) -> None:
        self.pages.clear()
        self._slug_to_folder.clear()
        self._slug_by_lower.clear()
        backlink_sets: dict[str, set[str]] = {}
        prepare_covers(self.wiki_path)

        for folder_name in WIKI_FOLDERS:
            folder = self.wiki_path / folder_name
            if not folder.is_dir():
                continue
            for md_file in sorted(folder.glob("*.md")):
                page = self._parse_file(md_file, folder_name)
                if page:
                    key = f"{folder_name}/{page.slug}"
                    self.pages[key] = page
                    self._slug_to_folder[page.slug] = folder_name
                    self._slug_by_lower[page.slug.lower()] = page.slug
                    backlink_sets[key] = set()

        self._compute_backlinks(backlink_sets)
        self._precompute_indexes()
        self.last_synced = self._read_sync_stamp()
        self.library = read_library_list(self.wiki_path)

    def _read_sync_stamp(self) -> datetime | None:
        """None when unknown: no stamp (local dev), or one we cannot trust."""
        path = self.wiki_path / SYNC_STAMP
        if not path.is_file():
            return None
        try:
            stamp = datetime.fromisoformat(path.read_text(encoding="utf-8").strip())
        except (OSError, ValueError) as e:
            logger.warning("Unreadable sync stamp %s: %s", path, e)
            return None
        return stamp if stamp.tzinfo else None

    def _parse_file(self, path: Path, folder_name: str) -> WikiPage | None:
        try:
            post = frontmatter.load(str(path))
        except Exception as e:
            logger.warning("Failed to parse %s: %s", path, e)
            return None

        slug = path.stem
        meta = post.metadata
        wiki_type = FOLDER_TO_TYPE.get(folder_name, folder_name)
        content = post.content
        title = str(meta.get("title", slug.replace("-", " ").title()))

        coverage = _block(meta, "coverage")
        status = str(coverage.get("status", "")).lower()

        kind = nice_kind(_block(meta, "bibliography").get("item_type"))
        authors = _authors(meta)
        # For other kinds the "cover" is just the first page of the text.
        embedded = _COVER_RE.search(content) if kind == "book" else None

        outlinks = [m[0].strip() for m in WIKILINK_RE.findall(content)]

        return WikiPage(
            slug=slug,
            folder=folder_name,
            title=title,
            type=wiki_type,
            created=str(meta.get("created", "")),
            updated=str(meta.get("updated", "")),
            tags=(tags := [str(t) for t in (meta.get("tags", []) or [])]),
            sources=meta.get("sources", []) or [],
            content=content,
            snippet=_make_snippet(content),
            kind=kind,
            coverage=status if status in ("full", "partial") else "unknown",
            coverage_note=str(coverage.get("reason") or ""),
            full_title=str(_block(meta, "bibliography").get("full_title") or title),
            authors=authors,
            cover=load_cover(self.wiki_path, embedded[1]) if embedded else None,
            outlinks=outlinks,
            _title_lower=title.lower(),
            search_title=fold(title),
            search_meta=fold(" ".join([slug, *tags, *authors])),
            search_body=fold(content),
        )

    def _compute_backlinks(self, backlink_sets: dict[str, set[str]]) -> None:
        for page in self.pages.values():
            # Canonical slugs, so a link written as [[sources/x]] counts as x.
            page.outlinks = [
                r[1] if (r := self.resolve_slug(s)) else s for s in page.outlinks
            ]
            for link_slug in page.outlinks:
                folder = self._slug_to_folder.get(link_slug)
                if folder and link_slug != page.slug:
                    backlink_sets[f"{folder}/{link_slug}"].add(page.slug)

        for key, slugs in backlink_sets.items():
            if slugs:
                self.pages[key].backlinks = sorted(slugs)

    def _precompute_indexes(self) -> None:
        self._all_pages = sorted(self.pages.values(), key=lambda p: p._title_lower)
        for folder_name in WIKI_FOLDERS:
            self._folder_pages[folder_name] = sorted(
                [p for p in self.pages.values() if p.folder == folder_name],
                key=lambda p: p._title_lower,
            )
        folder_counts = Counter(p.folder for p in self.pages.values())
        total_links = sum(len(p.outlinks) for p in self.pages.values())
        self._stats = WikiStats(
            total_pages=len(self.pages),
            counts=dict(folder_counts),
            total_links=total_links,
        )
        tag_set: set[str] = set()
        for p in self.pages.values():
            tag_set.update(str(t) for t in p.tags)
        self._all_tags = sorted(tag_set)
        self._tag_pages = {}
        for p in self._all_pages:
            for tag in set(p.tags):
                self._tag_pages.setdefault(tag, []).append(p)

    def get_page(self, folder: str, slug: str) -> WikiPage | None:
        return self.pages.get(f"{folder}/{slug}")

    def get_folder_pages(self, folder: str) -> list[WikiPage]:
        return self._folder_pages.get(folder, [])

    def get_all_pages(self) -> list[WikiPage]:
        return self._all_pages

    def get_stats(self) -> WikiStats:
        return self._stats or WikiStats()

    def get_all_tags(self) -> list[str]:
        return self._all_tags

    def pages_with_tag(self, tag: str) -> list[WikiPage]:
        return self._tag_pages.get(tag, [])

    def search(self, query: str, tags: list[str] | None = None) -> SearchResults:
        """Only looks at pages with all `tags`, so near matches have them too."""
        wanted = set(tags or ())
        return search_pages(query, [p for p in self._all_pages if wanted <= set(p.tags)])

    def resolve_slug(self, slug: str) -> tuple[str, str] | None:
        """Find the page a wikilink means, as (folder, slug).

        Accepts what Obsidian accepts: a folder prefix, a #heading, an .md
        suffix and different capitals.
        """
        name = slug.split("#")[0].strip().rsplit("/", 1)[-1].removesuffix(".md")
        found = self._slug_by_lower.get(name.lower())
        return (self._slug_to_folder[found], found) if found else None
