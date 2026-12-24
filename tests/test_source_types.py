"""Filtering the list of sources by type."""

import re
from pathlib import Path

import pytest

from app.source_types import source_type
from tests.conftest import write_page


@pytest.mark.parametrize(("kind", "expected"), [
    ("book", "book"), ("YouTube", "video"), ("web article", "article"), ("report", "document"),
    ("personal annotations", "notes"), ("", "unknown"), ("something new", "unknown"),
])
def test_groups(kind: str, expected: str) -> None:
    assert source_type(kind) == expected


@pytest.fixture
def client(wiki: Path, make_client):
    for slug, kind, tag in [("one", "book", "tea"), ("two", "book", "milk"), ("three", "youtube", "tea"),
                            ("four", "webarticle", "milk"), ("five", "web-article", "milk")]:
        write_page(wiki, "sources", slug, tags=f"[{tag}]", bibliography=f"{{item_type: {kind}}}")
    return make_client()


def rows(html: str) -> set[str]:
    return set(re.findall(r'<a href="/wiki/sources/([^"?]+)"', html))


def test_filter_by_type_also_with_tag_and_sorting(client) -> None:
    assert rows(client.get("/wiki/sources?kind=book").text) == {"one", "two"}
    assert rows(client.get("/wiki/sources?kind=article").text) == {"four", "five"}
    assert rows(client.get("/wiki/sources?kind=unknown").text) == {"tea-book"}
    assert len(rows(client.get("/wiki/sources?kind=nonsense").text)) == 6
    html = client.get("/wiki/sources?kind=book&tag=tea&sort=updated").text
    assert rows(html) == {"one"}
    assert "/wiki/sources?kind=video&amp;tag=tea&amp;sort=updated" in html  # switching keeps the rest
    assert '<input type="hidden" name="kind" value="book"' in html


def test_only_types_that_exist_and_only_for_sources(client) -> None:
    html = client.get("/wiki/sources").text
    assert 'aria-label="Type of source"' in html and "Videos" in html and "Podcasts" not in html
    assert "Type of source" not in client.get("/wiki/concepts").text
    assert "Type of source" not in client.get("/pages?kind=book").text
