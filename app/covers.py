"""Book covers in the colors of the wiki.

sync-wiki.sh sends the original files along in `.covers`. Each one is turned
into shades of one blue-to-cream scale, so all covers look like one series.
"""

from __future__ import annotations

import hashlib
import io
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

COVERS_DIR = ".covers"

# Dark, middle, light. The same colors as --cover-* in app.css. The middle one
# is there because blue mixed straight into cream turns khaki.
SCALE = ("#0b2b49", "#4d7799", "#f8e6b8")

_SIZE = (440, 660)
_MAX_PIXELS = 40_000_000
_LIGHT_FROM = 176  # of 255: from here a shade looks cream instead of blue
_SWAP_ABOVE = 0.5  # share of light pixels
_BLANK_ABOVE = 0.98


@dataclass(slots=True, frozen=True)
class Cover:
    data: bytes = field(repr=False)
    width: int
    height: int
    version: str


def _color_table() -> list[int]:
    dark, middle, light = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in SCALE)
    table = []
    for channel in range(3):
        for shade in range(256):
            start, end = (dark, middle) if shade < 128 else (middle, light)
            part = (shade % 128) / 127
            table.append(round(start[channel] + (end[channel] - start[channel]) * part))
    return table


def recolor(image: Image.Image) -> Image.Image | None:
    """Mostly blue with cream accents. None for a page with next to nothing on it."""
    grey = ImageOps.autocontrast(ImageOps.grayscale(image), cutoff=1)
    light = sum(grey.histogram()[_LIGHT_FROM:]) / (grey.width * grey.height)
    if light > _BLANK_ABOVE:
        return None
    if light > _SWAP_ABOVE:
        grey = ImageOps.invert(grey)
    return Image.merge("RGB", (grey, grey, grey)).point(_color_table())


@lru_cache(maxsize=2000)
def _make(path: Path, modified: int, size: int) -> Cover | None:
    """`modified` and `size` make a changed file count as a new one."""
    try:
        with Image.open(path, formats=("JPEG", "PNG")) as image:
            if image.width * image.height > _MAX_PIXELS:
                raise ValueError("too many pixels")
            image.draft("RGB", _SIZE)  # lets JPEG skip detail we throw away
            image = image.convert("RGB")
        image.thumbnail(_SIZE)
        result = recolor(image)
        if result is None:
            return None
        out = io.BytesIO()
        result.save(out, "WEBP", quality=78)
    except Exception as e:  # damaged files raise all kinds; none may stop the wiki
        logger.warning("Unusable cover %s: %r", path, e)
        return None
    data = out.getvalue()
    return Cover(data, *result.size, version=hashlib.sha256(data).hexdigest()[:12])


def prepare_covers(wiki_path: Path) -> None:
    """Make all covers at once, four side by side: a full set takes a while."""
    folder = wiki_path / COVERS_DIR
    if folder.is_dir():
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda path: load_cover(wiki_path, path.name), folder.iterdir()))


def load_cover(wiki_path: Path, name: str) -> Cover | None:
    """None when there is no usable cover. Unchanged files are made only once."""
    path = wiki_path / COVERS_DIR / Path(name).name
    try:
        stat = path.stat()
    except OSError:
        return None
    return _make(path, stat.st_mtime_ns, stat.st_size)
