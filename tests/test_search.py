from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from app.search import SearchResults
from app.wiki import WikiStore
from tests.conftest import write_page


@pytest.fixture
def search(tmp_path: Path) -> Callable[[str], SearchResults]:
    write_page(tmp_path, "sources", "brewing", "Water and heat.",
               title="Practical Brewing for Everyone", tags="[kitchen]",
               bibliography='{author: "Ada Leaf"}')
    write_page(tmp_path, "sources", "pottery", "Clay.", title="Pottery",
               bibliography='{authors: ["Bo Kiln", "Cy Glaze"]}')
    write_page(tmp_path, "concepts", "aroma", "Brewing is practical. " * 30, title="Aroma")
    write_page(tmp_path, "concepts", "cafe", "The main thing.", title="Café culture")
    store = WikiStore(tmp_path)
    store.load()
    return store.search


def slugs(results: SearchResults) -> list[str]:
    return [p.slug for p in results.pages]


@pytest.mark.parametrize("query", [
    "practical brewing", "brewing practical", "practical brew", "Practical, BREWING!",
])
def test_title_match_comes_first_in_any_order_and_half_typed(
    search: Callable[[str], SearchResults], query: str,
) -> None:
    assert slugs(search(query)) == ["brewing", "aroma"]


@pytest.mark.parametrize(("query", "expected"), [
    ("leaf", ["brewing"]), ("glaze", ["pottery"]), ("kitchen", ["brewing"]), ("cafe", ["cafe"]),
])
def test_finds_authors_tags_and_words_with_accents(
    search: Callable[[str], SearchResults], query: str, expected: list[str],
) -> None:
    assert slugs(search(query)) == expected


def test_long_words_match_inside_others_but_short_ones_do_not(
    search: Callable[[str], SearchResults],
) -> None:
    assert slugs(search("ottery")) == ["pottery"]
    assert slugs(search("ai")) == []


def test_near_matches_when_no_page_has_every_word(
    search: Callable[[str], SearchResults],
) -> None:
    results = search("pottery kitchen")
    assert not results.complete
    assert set(slugs(results)) == {"pottery", "brewing"}


@pytest.mark.parametrize("query", ["zzzz", "!?", ""])
def test_nothing_found(search: Callable[[str], SearchResults], query: str) -> None:
    assert slugs(search(query)) == []


def test_page_says_when_results_only_come_close(client: TestClient) -> None:
    assert "come closest" in client.get("/search?q=oolong+zzzz").text
    assert "come closest" not in client.get("/search?q=oolong").text


def test_results_can_be_filtered_by_tags(client: TestClient) -> None:
    html = client.get("/search?q=tea").text
    assert 'href="/search?q=tea&amp;tag=area%2Fone"' in html
    html = client.get("/search?q=tea&tag=area/one&tag=tea").text
    assert "/wiki/sources/tea-book" in html and "/wiki/concepts/green-tea" not in html
    assert "1 results" in html
    assert 'href="/search?q=tea&amp;tag=tea"' in html  # removes area/one
    # Pressing Enter in the header field keeps the tags.
    header = html[html.index("<header"):html.index("</header>")]
    assert header.count('type="hidden" name="tag"') == 2


def test_no_results_with_a_tag_still_lets_you_remove_it(client: TestClient) -> None:
    html = client.get("/search?q=tea&tag=nope").text
    assert "Nothing found with these filters" in html and 'aria-label="Remove tag nope"' in html
    assert 'name="tag"' not in client.get("/search?q=tea").text.split("</header>")[0]


def test_results_can_be_filtered_by_type_and_tag_together(client: TestClient) -> None:
    html = client.get("/search?q=tea&type=concepts&tag=tea").text
    assert "/wiki/concepts/green-tea" in html and 'href="/wiki/sources/tea-book"' not in html
    # Other types keep the tag; the counts do not depend on the chosen type.
    assert 'href="/search?q=tea&amp;type=sources&amp;tag=tea"' in html
    assert re.search(r'type=sources[^>]*>Sources\s*<span class="number">1<', html)
    assert 'href="/search?q=tea&amp;type=concepts"' in html  # removes the tag
    header = html[html.index("<header"):html.index("</header>")]
    assert 'name="type" value="concepts"' in header


def test_unknown_type_shows_everything(client: TestClient) -> None:
    html = client.get("/search?q=tea&type=nonsense").text
    assert 'href="/wiki/sources/tea-book"' in html and "nonsense" not in html
