#!/usr/bin/env python3
"""List the Library documents that have no wiki page yet.

    library-list.py <library-dir> <wiki-sources-dir> <output.json>

Only reads the Library and the wiki; writes nothing but the output file.
sync-wiki.sh runs it before every sync with the Python that comes with macOS
(3.9), so: standard library only. It follows the same rules as the Librarian,
so "waiting" here means the Librarian will pick it up.
"""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

# foo.pdf, foo_text.md, foo_meta.md ... together are one document: foo.
SIDECARS = ("_text", "_meta", "_notes", "_wisdom")
BODY_TYPES = (
    ".pdf", ".html", ".htm", ".epub", ".txt", ".md",
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp",
)
FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---", re.DOTALL)
QUOTED_FILE = re.compile(
    r"([\"'])(.+?\.(?:" + "|".join(t[1:] for t in BODY_TYPES) + r"))\1", re.IGNORECASE)


def split_name(path: Path) -> tuple[str, str]:
    """(document, part): foo_text.md gives (foo, _text), foo.pdf gives (foo, .pdf)."""
    stem, ext = path.stem, path.suffix.lower()
    if ext in (".jpg", ".jpeg") and stem.endswith("_cover"):
        return stem[: -len("_cover")], "_cover"
    if ext == ".md":
        for part in SIDECARS:
            if stem.endswith(part):
                return stem[: -len(part)], part
    return stem, ext


def has_body(parts: dict[str, Path]) -> bool:
    """Transcripts and articles have no original file; their _text.md counts."""
    return "_text" in parts or any(part in BODY_TYPES for part in parts)


def documents(library: Path) -> list[dict[str, Path]]:
    found: dict[tuple[str, str], dict[str, Path]] = {}
    # Links are not followed: they could point outside the Library.
    for folder, _, names in os.walk(library, onerror=_stop):
        for name in names:
            path = Path(folder, name)
            if name.startswith(".") or path.is_symlink():
                continue
            document, part = split_name(path)
            found.setdefault((folder, document), {})[part] = path
    return [parts for parts in found.values() if has_body(parts)]


def _stop(error: OSError) -> None:
    raise error  # an unreadable folder would otherwise silently shorten the list


def same(name: str) -> str:
    return unicodedata.normalize("NFC", name)


def used_files(sources: Path) -> set[str]:
    """Every file name in the frontmatter of the wiki's source pages."""
    used = set()
    for page in sources.glob("*.md"):
        header = FRONTMATTER.match(page.read_text(encoding="utf-8", errors="replace"))
        if header:
            used.update(same(os.path.basename(m[1])) for m in QUOTED_FILE.findall(header[1]))
    return used


def details(meta: Path | None) -> dict[str, str]:
    """The simple `key: value` lines of a _meta.md."""
    if meta is None:
        return {}
    header = FRONTMATTER.match(meta.read_text(encoding="utf-8", errors="replace"))
    pairs = re.findall(r"^(\w+):[ \t]*(\S.*?)[ \t]*$", header[1] if header else "", re.MULTILINE)
    return {key: re.sub(r"^([\"'])(.*)\1$", r"\2", value) for key, value in pairs}


def describe(parts: dict[str, Path], library: Path) -> dict[str, str]:
    path = next(iter(parts.values()))
    meta = details(parts.get("_meta"))
    newest = max(p.stat().st_mtime for p in parts.values())
    folder = path.parent.relative_to(library).as_posix()
    return {
        "title": meta.get("title") or split_name(path)[0],
        "kind": meta.get("item_type", ""),
        "folder": "" if folder == "." else folder,
        "added": meta.get("date_added_to_library") or datetime.fromtimestamp(newest).isoformat(),
    }


def make_list(library: Path, sources: Path) -> dict[str, object]:
    found, used = documents(library), used_files(sources)
    if not found or not used:
        raise ValueError(f"nothing found in {library if not found else sources}")
    waiting = [d for d in found if not any(same(p.name) in used for p in d.values())]
    return {
        "made": datetime.now().astimezone().isoformat(timespec="seconds"),
        "documents": len(found),
        "waiting": sorted((describe(d, library) for d in waiting), key=lambda d: d["title"]),
    }


def main(args: list[str]) -> int:
    if len(args) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    library, sources, output = map(Path, args)
    try:
        result = make_list(library, sources)
        new = output.with_name(output.name + ".new")
        new.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        new.replace(output)  # a failed run leaves the previous list in place
    except (OSError, ValueError) as error:
        print(f"library-list: {error}", file=sys.stderr)
        return 1
    print(f"library-list: {result['documents']} documents, {len(result['waiting'])} waiting")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
