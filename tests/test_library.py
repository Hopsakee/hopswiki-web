"""The waiting list: made on the Mac by library-list.py, shown on /library."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from tests.conftest import TOKEN, write_page

SCRIPT = Path(__file__).parent.parent / "library-list.py"
spec = importlib.util.spec_from_file_location("library_list", SCRIPT)
library_list = importlib.util.module_from_spec(spec)
spec.loader.exec_module(library_list)


@pytest.mark.parametrize(("name", "expected"), [
    ("foo_wisdom.md", ("foo", "_wisdom")), ("foo_text.md", ("foo", "_text")),
    ("foo.md", ("foo", ".md")), ("foo_cover.jpg", ("foo", "_cover")),
    ("foo_notes.pdf", ("foo_notes", ".pdf")), ("foo_text.html", ("foo_text", ".html")),
])
def test_files_of_one_document_share_a_name(name: str, expected: tuple[str, str]) -> None:
    assert library_list.split_name(Path(name)) == expected


@pytest.fixture
def library(tmp_path: Path) -> Path:
    root = tmp_path / "library"
    (root / "area" / "shelf").mkdir(parents=True)

    def add(name: str, text: str = "x") -> None:
        (root / "area" / "shelf" / name).write_text(text)

    add("done.pdf"), add("done_meta.md")
    add("it's old.PDF")
    add("picture.PNG")
    add("talk_text.md")
    add("talk_meta.md", '---\ntitle: "Talk: part \'one\'"\nitem_type: podcast\nurl:\n'
                        'date_added_to_library: "2026-02-01T10:00:00"\n---\n')
    add("loose_meta.md"), add(".hidden.pdf")
    secret = tmp_path / "secret.pdf"
    secret.write_text("x")
    (root / "area" / "linked.pdf").symlink_to(secret)
    return root


@pytest.fixture
def sources(tmp_path: Path) -> Path:
    folder = tmp_path / "sources"
    folder.mkdir()
    (folder / "a.md").write_text(
        '---\nsources: ["done.pdf", "/old/path/it\'s old.PDF"]\n---\n"talk_text.md"')
    (folder / "b.md").write_text("---\nsources:\n  - 'picture.PNG'\n---\n")
    return folder


def test_lists_only_documents_without_a_page(library: Path, sources: Path) -> None:
    result = library_list.make_list(library, sources)
    assert result["documents"] == 4
    assert result["waiting"] == [{
        "title": "Talk: part 'one'", "kind": "podcast", "folder": "area/shelf",
        "added": "2026-02-01T10:00:00",
    }]


def test_failure_keeps_the_previous_list(tmp_path: Path, sources: Path) -> None:
    output = tmp_path / "list.json"
    output.write_text("previous")
    (tmp_path / "empty").mkdir()
    for library in ("empty", "missing"):
        assert library_list.main([str(tmp_path / library), str(sources), str(output)]) == 1
    assert output.read_text() == "previous"


def make_list_file(wiki: Path, title: str) -> None:
    (wiki / ".library.json").write_text(json.dumps({
        "made": "2026-02-03T04:30:00+01:00", "documents": 5,
        "waiting": [{"title": title, "kind": "web-article", "folder": "a/b", "added": "2026-02-01"}],
    }))


def test_page_shows_the_list_and_reload_refreshes_it(wiki: Path, make_client) -> None:
    make_list_file(wiki, "<b>First")
    client = make_client()
    html = client.get("/library").text
    assert "&lt;b&gt;First" in html and "web article" in html and "Added 1 Feb 2026" in html
    assert "5 documents: 4 in the wiki, 1 waiting" in html
    make_list_file(wiki, "Second")
    assert client.post("/_reload", headers={"X-Reload-Token": TOKEN}).status_code == 200
    assert "Second" in client.get("/library").text


@pytest.mark.parametrize("content", [None, "{", "[]", '{"made": "2026-02-03"}'])
def test_missing_or_broken_list_is_unknown_not_zero(wiki: Path, make_client, content) -> None:
    if content is not None:
        (wiki / ".library.json").write_text(content)
    html = make_client().get("/library").text
    assert "not available" in html and ">?<" in html


def test_shows_how_completely_sources_were_read(wiki: Path, make_client) -> None:
    write_page(wiki, "sources", "half", coverage='{status: partial, reason: "Only part one"}',
               bibliography="{item_type: book}")
    write_page(wiki, "sources", "whole", coverage='{status: full, reason: "All of it"}')
    client = make_client()
    part, full, unknown = (client.get(f"/library?show={s}").text for s in ("partial", "full", "unknown"))
    assert "Half" in part and "Only part one" in part and "book" in part
    assert "Whole" in full and "All of it" not in full
    assert "Tea Book" in unknown
