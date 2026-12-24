"""Covers: copied by library-covers.py, recolored by app/covers.py, shown next to sources."""

from __future__ import annotations

import importlib.util
import io
import os
import re
import struct
import zlib
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from app import covers
from app.components.cover import cover_title
from app.server import STATIC_DIR
from tests.conftest import TOKEN, write_page

SCRIPT = Path(__file__).parent.parent / "library-covers.py"
spec = importlib.util.spec_from_file_location("library_covers", SCRIPT)
library_covers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(library_covers)


def picture(path: Path, paper: str = "white", ink: str | None = "black") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (300, 400), paper)
    if ink:
        ImageDraw.Draw(image).rectangle((50, 100, 250, 200), fill=ink)
    image.save(path)
    return path


def is_blue(pixel: tuple[int, int, int]) -> bool:
    return pixel[2] > pixel[0]


@pytest.mark.parametrize(("paper", "ink"), [("white", "black"), ("black", "white")])
def test_the_large_areas_are_always_blue(paper: str, ink: str) -> None:
    image = Image.new("RGB", (300, 400), paper)
    ImageDraw.Draw(image).rectangle((50, 100, 250, 200), fill=ink)
    result = covers.recolor(image)
    assert is_blue(result.getpixel((5, 5))) and not is_blue(result.getpixel((150, 150)))


def test_colors_are_the_ones_in_the_stylesheet() -> None:
    css = (STATIC_DIR / "app.css").read_text()
    assert tuple(re.search(rf"--cover-{n}: (#\w+)", css)[1] for n in ("dark", "middle", "cream")) == covers.SCALE


@pytest.fixture
def book(wiki: Path) -> Path:
    write_page(wiki, "sources", "my-book", "![[my-book_cover.jpg|200]]\n\nText.", title="My Book",
               bibliography="{item_type: book, author: A. Writer}")
    return wiki / ".covers" / "my-book_cover.jpg"


def shown(client, path: str) -> str | None:
    found = re.search(r'src="(/cover/[^"]+)"', client.get(path).text)
    return found and found[1]


def test_a_book_shows_its_own_cover_everywhere(book: Path, make_client) -> None:
    picture(book)
    client = make_client()
    for path in ("/", "/wiki/sources", "/wiki/sources/my-book", "/search?q=my+book"):
        r = client.get(shown(client, path))
        assert (r.status_code, r.headers["content-type"]) == (200, "image/webp")


def test_a_changed_cover_gets_a_new_address(book: Path, make_client) -> None:
    picture(book)
    client = make_client()
    before = shown(client, "/wiki/sources/my-book")
    picture(book, "black", "red")
    os.utime(book, (1, 1))
    assert client.post("/_reload", headers={"X-Reload-Token": TOKEN}).status_code == 200
    assert shown(client, "/wiki/sources/my-book") not in (None, before)


@pytest.mark.parametrize("problem", ["missing", "blank", "broken", "bad chunk", "other format"])
def test_without_a_usable_cover_one_is_drawn(book: Path, make_client, problem: str) -> None:
    book.parent.mkdir()
    if problem == "blank":
        picture(book, ink=None)
    elif problem == "broken":
        book.write_bytes(b"\xff\xd8\xffnope")
    elif problem == "bad chunk":
        # A valid picture with an empty color profile behind it: Pillow fails on
        # that with an error of its own kind, which must not stop the wiki.
        out = io.BytesIO()
        Image.effect_noise((300, 400), 90).save(out, "PNG")
        data = out.getvalue()
        chunk = struct.pack(">I", 0) + b"iCCP" + struct.pack(">I", zlib.crc32(b"iCCP"))
        book.write_bytes(data[:-12] + chunk + data[-12:])
    elif problem == "other format":
        Image.new("RGB", (300, 400), "red").save(book, "GIF")
    client = make_client()
    html = client.get("/wiki/sources/my-book").text
    assert 'class="cover drawn book"' in html and "A. Writer" in html
    assert client.get("/cover/my-book").status_code == 404


def test_drawn_covers_are_stable_escaped_and_only_for_sources(wiki: Path, make_client) -> None:
    write_page(wiki, "sources", "talk", title='"<b>Talk: part one"', bibliography="{item_type: podcast}")
    client = make_client()
    html = client.get("/wiki/sources/talk").text
    assert "drawn podcast" in html and "<b>" not in html
    assert html == client.get("/wiki/sources/talk").text
    assert "drawn" not in client.get("/wiki/concepts").text


@pytest.mark.parametrize(("raw", "expected"), [
    ("#12 - Green: a short story", ("Green: a short story", "")),
    ("34. Black Tea: The Voyage (Part 2)", ("Black Tea", "The Voyage (Part 2)")),
    ("7 Kinds of Tea (Writer, 2001)", ("7 Kinds of Tea", "")),
    ("(untitled)", ("(untitled)", "")), ("", ("", "")),
])
def test_title_on_the_cover(raw: str, expected: tuple[str, str]) -> None:
    assert cover_title(raw) == expected


def test_copies_only_real_images_that_are_in_use(tmp_path: Path) -> None:
    library, sources, output = (tmp_path / n for n in ("library", "sources", "out"))
    embeds = ["good", "photo", "link", "text", "gone"]
    write_page(tmp_path, "sources", "a", "\n".join(f"![[{n}_cover.jpg|200]]" for n in embeds))
    picture(library / "deep" / "good_cover.jpg")
    picture(library / "photo_cover.jpg")
    picture(library / "unused_cover.jpg")
    picture(tmp_path / "secret.jpg")
    (library / "link_cover.jpg").symlink_to(tmp_path / "secret.jpg")
    (library / "text_cover.jpg").write_text("not an image")
    output.mkdir()
    (output / "old_cover.jpg").write_text("x")

    args = [str(library), str(sources), str(output)]
    assert library_covers.main(args) == 0
    assert sorted(p.name for p in output.iterdir()) == ["good_cover.jpg", "photo_cover.jpg"]
    assert all(p.stat().st_mode & 0o777 == 0o644 for p in output.iterdir())

    first = (output / "good_cover.jpg").stat().st_ino
    assert library_covers.main(args) == 0
    assert (output / "good_cover.jpg").stat().st_ino == first  # unchanged, not copied again

    assert library_covers.main([str(tmp_path / "missing"), str(sources), str(output)]) == 1
    assert len(list(output.iterdir())) == 2  # a failed run keeps what was there
