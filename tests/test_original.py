"""The file name of the original on source pages."""

import pytest

from app.components.original import original_files
from tests.conftest import write_page


@pytest.mark.parametrize(("sources", "expected"), [
    (["tea.epub", "tea_cover.jpg", "tea_meta.md", "tea_text.md"], ("Original", ["tea.epub"])),
    (["talk_meta.md", "talk_text.md", "talk_notes.md"], ("Text file", ["talk_text.md"])),
    (["/old/place/Black tea.pdf"], ("Original", ["Black tea.pdf"])),
    (["tea.pdf", "tea-1.jpg"], ("Original", ["tea.pdf"])),
    (["poster.PNG", "poster_meta.md"], ("Original", ["poster.PNG"])),
    (["one.pdf", "two.pdf", "one.pdf"], ("Original", ["one.pdf", "two.pdf"])),
    (["some-page"], ("Text file", [])), ([], ("Text file", [])),
])
def test_picks_the_original(sources: list[str], expected: tuple[str, list[str]]) -> None:
    assert original_files(sources) == expected


def test_shown_on_sources_only_and_escaped(wiki, make_client) -> None:
    write_page(wiki, "sources", "odd", sources='["a<b>.pdf"]')
    client = make_client()
    assert "<code>tea-book.pdf</code>" in client.get("/wiki/sources/tea-book").text
    assert "a&lt;b&gt;.pdf" in client.get("/wiki/sources/odd").text
    assert 'class="original"' not in client.get("/wiki/concepts/green-tea").text
