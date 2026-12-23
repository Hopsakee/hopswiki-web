"""Every page answers, and the URL alone decides what it shows."""

import re

import pytest
from starlette.testclient import TestClient

from tests.conftest import write_page


@pytest.mark.parametrize("path", [
    "/", "/pages", "/search", "/search?q=tea", "/help", "/wiki/concepts", "/wiki/syntheses",
    "/wiki/sources/tea-book", "/pages?sort=nonsense&page=abc", "/pages?page=999",
    "/library", "/library?show=full", "/library?show=nonsense&sort=nonsense&page=9",
])
def test_pages_answer_with_one_complete_document(client: TestClient, path: str) -> None:
    r = client.get(path)
    assert r.status_code == 200
    assert r.text.lower().count("<!doctype html>") == 1
    assert r.text.count("<h1") == 1
    assert "https://cdn" not in r.text


@pytest.mark.parametrize("path", ["/nope", "/wiki/nope", "/wiki/concepts/nope", "/preview/concepts/nope"])
def test_unknown_pages_are_404(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_article_shows_text_related_and_origin(client: TestClient) -> None:
    html = client.get("/wiki/concepts/green-tea").text
    assert "Read next" in html and "Tea Book" in html
    assert "Linked from 1 page" in html and "Based on 1 source" in html
    assert "1 Jan 2026" in html


def test_titles_are_escaped_and_type_follows_the_folder(client: TestClient) -> None:
    html = client.get("/wiki/concepts/oolong").text
    assert "Oolong &amp; more" in html
    assert "type-concept" in html and "type-entitie" not in html


def test_filter_on_tags_with_a_slash_and_on_several_tags(client: TestClient) -> None:
    def rows(path: str) -> list[str]:
        return re.findall(r'<li>\s*<a href="(/wiki/[^"]+)"', client.get(path).text)

    assert rows("/pages?tag=area%2Fone") == ["/wiki/sources/tea-book"]
    assert len(rows("/pages?tag=tea")) == 3
    assert rows("/pages?tag=tea&tag=area/one") == ["/wiki/sources/tea-book"]
    assert rows("/pages?tag=nope") == []
    assert rows("/pages?sort=updated")[:2] == ["/wiki/sources/tea-book", "/wiki/concepts/green-tea"]


def test_search_and_its_input_is_escaped(client: TestClient) -> None:
    assert "/wiki/concepts/oolong" in client.get("/search?q=oxidised").text
    assert "Nothing found" in client.get("/search?q=zzzz").text
    assert "<script>x" not in client.get('/search?q="><script>x').text


def test_theme_follows_the_cookie(client: TestClient) -> None:
    assert 'data-theme="dark"' in client.get("/").text
    client.cookies.set("theme", "light")
    assert 'data-theme="light"' in client.get("/").text
    client.cookies.set("theme", "bogus")
    assert 'data-theme="dark"' in client.get("/").text


def test_static_files_and_no_raw_wiki_access(client: TestClient) -> None:
    css = re.search(r'href="(/static/app\.css[^"]+)"', client.get("/").text)
    assert css and client.get(css[1]).status_code == 200
    assert client.get("/static/data/wiki/sources/tea-book.md").status_code == 404


def test_long_lists_are_paged(wiki, make_client) -> None:
    for n in range(60):
        write_page(wiki, "entities", f"person-{n:02}")
    client = make_client()
    first, second = (client.get(f"/wiki/entities?page={n}").text for n in (1, 2))
    assert "60 pages · showing 1–50" in first and "Person-00" in first
    assert "showing 51–60" in second and "Person-59" in second
