"""The /_reload contract the sync job depends on."""

import shutil

from tests.conftest import TOKEN, write_page

AUTH = {"X-Reload-Token": TOKEN}


def test_reload_picks_up_new_pages(wiki, client) -> None:
    write_page(wiki, "concepts", "matcha")
    assert client.get("/wiki/concepts/matcha").status_code == 404
    r = client.post("/_reload", headers=AUTH)
    assert r.status_code == 200
    assert {k: r.json()[k] for k in ("status", "pages", "delta")} == {"status": "ok", "pages": 4, "delta": 1}
    assert {"elapsed_ms", "loaded_at"} <= r.json().keys()
    assert client.get("/wiki/concepts/matcha").status_code == 200


def test_wrong_missing_or_unset_token(make_client) -> None:
    client = make_client()
    assert client.post("/_reload").status_code == 401
    assert client.post("/_reload", headers={"X-Reload-Token": "nope"}).status_code == 401
    assert make_client(token="").post("/_reload", headers={"X-Reload-Token": ""}).status_code == 503


def test_second_reload_right_away_is_throttled(make_client) -> None:
    client = make_client(interval=30)
    assert client.post("/_reload", headers=AUTH).status_code == 200
    r = client.post("/_reload", headers=AUTH)
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0


def test_empty_wiki_folder_keeps_the_live_pages(wiki, client) -> None:
    for folder in ("sources", "concepts"):
        shutil.rmtree(wiki / folder)
    assert client.post("/_reload", headers=AUTH).status_code == 500
    assert client.get("/wiki/concepts/oolong").status_code == 200
