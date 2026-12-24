#!/usr/bin/env python3
"""Copy the covers that the wiki uses out of the Library.

    library-covers.py <library-dir> <wiki-sources-dir> <output-dir>

Only reads the Library and the wiki. Afterwards the output folder holds exactly
the covers in use; sync-wiki.sh sends that folder along. Like library-list.py it
runs on the Python that comes with macOS (3.9): standard library only.

The Library can be written to by others, so nothing in it is trusted: links are
not followed, and only real JPEG and PNG files are copied.
"""

from __future__ import annotations

import os
import re
import stat
import sys
import unicodedata
from pathlib import Path

COVER = re.compile(r"!\[\[(?:[^\]|]*/)?([^\]|/]+_cover\.(?:jpe?g|png))(?:\\?\|[^\]]*)?\]\]", re.IGNORECASE)
IMAGE_STARTS = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")
MAX_BYTES = 20_000_000


def same(name: str) -> str:
    return unicodedata.normalize("NFC", name)


def covers_in_use(sources: Path) -> set[str]:
    return {same(name) for page in sources.glob("*.md")
            for name in COVER.findall(page.read_text(encoding="utf-8", errors="replace"))}


def _stop(error: OSError) -> None:
    raise error  # an unreadable folder would otherwise silently drop covers


def copy_cover(source: Path, target: Path) -> bool:
    """False if it is not an image we want. Skips the copy if nothing changed."""
    try:
        handle = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError as error:
        print(f"library-covers: skipped {source.name}: {error.strerror}", file=sys.stderr)
        return False
    with os.fdopen(handle, "rb") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_BYTES:
            return False
        if target.is_file():
            old = target.stat()
            if (old.st_size, int(old.st_mtime)) == (info.st_size, int(info.st_mtime)):
                return True
        data = file.read(MAX_BYTES + 1)
    if not data.startswith(IMAGE_STARTS):
        return False
    new = target.with_name(target.name + ".new")
    new.write_bytes(data)
    new.chmod(0o644)  # the web app runs as another user on the server
    os.utime(new, (info.st_mtime, info.st_mtime))
    new.replace(target)
    return True


def collect(library: Path, sources: Path, output: Path) -> tuple[int, int]:
    wanted = covers_in_use(sources)
    if not wanted:
        raise ValueError(f"no covers used in {sources}")
    found = {}
    for folder, _, names in os.walk(library, onerror=_stop):
        for name in names:
            if same(name) in wanted:
                found.setdefault(same(name), Path(folder, name))
    if not found:
        raise ValueError(f"no covers found in {library}")
    output.mkdir(mode=0o755, exist_ok=True)
    kept = {name for name, path in found.items() if copy_cover(path, output / name)}
    for old in output.iterdir():
        if same(old.name) not in kept:
            old.unlink()
    return len(kept), len(wanted)


def main(args: list[str]) -> int:
    if len(args) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        kept, wanted = collect(*map(Path, args))
    except (OSError, ValueError) as error:
        print(f"library-covers: {error}", file=sys.stderr)
        return 1
    print(f"library-covers: {kept} of {wanted} covers")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
