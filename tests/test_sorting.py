import re

from starlette.testclient import TestClient

from tests.conftest import write_page


def rows(client: TestClient, path: str) -> list[str]:
    return re.findall(r'<li>\s*<a href="/wiki/\w+/([^"]+)"', client.get(path).text)


def test_every_sort_can_be_reversed(client: TestClient) -> None:
    assert rows(client, "/pages") == ["green-tea", "oolong", "tea-book"]
    assert rows(client, "/pages?order=reverse") == ["tea-book", "oolong", "green-tea"]
    # Most linked to first; a tie stays A to Z.
    assert rows(client, "/pages?sort=backlinks")[0] == "oolong"
    assert rows(client, "/pages?sort=backlinks&order=reverse")[-1] == "oolong"


def test_pages_without_a_date_stay_last_in_both_directions(client: TestClient) -> None:
    assert rows(client, "/pages?sort=updated") == ["tea-book", "green-tea", "oolong"]
    assert rows(client, "/pages?sort=updated&order=reverse") == ["green-tea", "tea-book", "oolong"]


def test_direction_survives_paging_and_tags_but_not_another_sort(wiki, make_client) -> None:
    for n in range(60):
        write_page(wiki, "entities", f"person-{n:02}", tags="[people]")
    html = make_client().get("/wiki/entities?sort=updated&order=reverse").text
    assert "?sort=updated&amp;order=reverse&amp;page=2" in html
    assert "?tag=people&amp;sort=updated&amp;order=reverse" in html
    assert '<input type="hidden" name="order" value="reverse">' in html
    assert 'href="/wiki/entities?sort=backlinks"' in html
    assert "Order: oldest first. Change to newest first" in html


def test_search_results_show_when_a_page_was_updated(client: TestClient) -> None:
    assert "Updated 1 Jan 2026" in client.get("/search?q=green").text
