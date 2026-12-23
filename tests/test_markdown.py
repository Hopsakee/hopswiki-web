"""Links and layout of rendered wiki text."""

from pathlib import Path

import pytest

from app.components.markdown import render_wiki_markdown
from app.wiki import WikiStore


@pytest.fixture
def store(wiki: Path) -> WikiStore:
    s = WikiStore(wiki)
    s.load()
    return s


@pytest.mark.parametrize("link", [
    "[[oolong]]", "[[Oolong]]", "[[concepts/oolong]]", "[[oolong.md]]", "[[oolong#History]]",
])
def test_every_way_to_write_a_link_reaches_the_page(store: WikiStore, link: str) -> None:
    html = render_wiki_markdown(link, store).html
    assert 'href="/wiki/concepts/oolong"' in html
    assert ">Oolong &amp; more</a>" in html


def test_link_text_also_inside_a_table(store: WikiStore) -> None:
    html = render_wiki_markdown("| a | b |\n|---|---|\n| [[oolong\\|the tea]] | x |", store).html
    assert ">the tea</a>" in html
    assert html.count("<td>") == 2


def test_missing_page_is_text_not_a_link(store: WikiStore) -> None:
    html = render_wiki_markdown("[[not-there]]", store).html
    assert "<a" not in html
    assert "not there" in html


def test_web_addresses_are_clickable_but_file_names_are_not(store: WikiStore) -> None:
    html = render_wiki_markdown("https://example.org/x and [y](https://example.org/y), main.py", store).html
    assert html.count('class="external"') == 2
    assert html.count("<a ") == 2


def test_code_images_and_raw_html(store: WikiStore) -> None:
    assert "<code>[[oolong]]</code>" in render_wiki_markdown("`[[oolong]]`", store).html
    assert render_wiki_markdown("![[cover.jpg|200]]", store).html.strip() == ""
    html = render_wiki_markdown("<script>alert(1)</script> [x](javascript:alert(1))", store).html
    assert "<script" not in html
    assert "href" not in html


def test_title_is_not_repeated_and_headings_get_unique_anchors(store: WikiStore) -> None:
    r = render_wiki_markdown("# Tea\n\n## Één\n\n## Één", store, "Tea")
    assert "<h1" not in r.html
    assert [h.anchor for h in r.headings] == ["een", "een-2"]


def test_wrapped_lines_flow_but_short_lines_stay(store: WikiStore) -> None:
    long = "word " * 16
    assert "<br" not in render_wiki_markdown(f"{long.strip()}\nnext", store).html
    assert "<br" in render_wiki_markdown("Author: A\nYear: 2020", store).html


def test_callout_is_one_quote_with_its_title(store: WikiStore) -> None:
    html = render_wiki_markdown("> [!note] Careful\n> Text here", store).html
    assert html.count("<blockquote>") == 1
    assert "<strong>Careful</strong>" in html and "[!note]" not in html


def test_links_count_as_backlinks_however_they_are_written(store: WikiStore) -> None:
    assert store.get_page("concepts", "oolong").backlinks == ["green-tea", "tea-book"]
