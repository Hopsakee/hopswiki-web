from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from app.config import Settings
from app.server import create_app
from app.wiki import WikiStore

TOKEN = "test-token-of-enough-length"


def write_page(root: Path, folder: str, slug: str, body: str = "", **meta: object) -> None:
    (root / folder).mkdir(parents=True, exist_ok=True)
    lines = [f"title: {meta.pop('title', slug.title())}", *(f"{k}: {v}" for k, v in meta.items())]
    (root / folder / f"{slug}.md").write_text("---\n" + "\n".join(lines) + f"\n---\n{body}")


@pytest.fixture
def wiki(tmp_path: Path) -> Path:
    write_page(tmp_path, "sources", "tea-book", "# Tea Book\n\nAbout [[green-tea|green]] and [[concepts/oolong]].",
               title="Tea Book", updated="2026-02-03", tags="[tea, area/one]", sources="[tea-book.pdf]")
    write_page(tmp_path, "concepts", "green-tea", "See [[missing-page]] and [[Oolong]].",
               title="Green Tea", updated="2026-01-01", tags="[tea]", sources="[tea-book]")
    write_page(tmp_path, "concepts", "oolong", "Half oxidised.", title="Oolong & more", type="entitie", tags="[tea]")
    return tmp_path


@pytest.fixture
def make_client(wiki: Path) -> Callable[..., TestClient]:
    def make(token: str = TOKEN, interval: float = 0) -> TestClient:
        store = WikiStore(wiki)
        store.load()
        settings = Settings(wiki_path=wiki, title="Hopswiki", host="", port=0, dark_mode=True,
                            reload_token=token, reload_min_interval_s=interval)
        return TestClient(create_app(settings, store))
    return make


@pytest.fixture
def client(make_client: Callable[..., TestClient]) -> TestClient:
    return make_client()
