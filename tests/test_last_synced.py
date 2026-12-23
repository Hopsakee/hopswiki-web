"""When the wiki was last synced: read from the stamp the sync job sends along."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.components.sync_status import sync_status
from app.wiki import SYNC_STAMP, WikiStore

CET = timezone(timedelta(hours=1))
SYNCED = datetime(2026, 12, 23, 15, 7, 35, tzinfo=CET)


def make_store(root: Path, stamp: str | None) -> WikiStore:
    (root / "concepts").mkdir(exist_ok=True)
    (root / "concepts" / "a.md").write_text("---\ntitle: A\n---\ntext")
    if stamp is not None:
        (root / SYNC_STAMP).write_text(stamp)
    store = WikiStore(root)
    store.load()
    return store


def test_reads_stamp_as_written_by_date(tmp_path: Path) -> None:
    assert make_store(tmp_path, "2026-12-23T15:07:35+0100\n").last_synced == SYNCED


def test_missing_or_broken_stamp_is_unknown_and_pages_still_load(tmp_path: Path) -> None:
    for stamp in (None, "", "garbage", "2026-12-23T15:07:35"):  # last: no timezone
        store = make_store(tmp_path, stamp)
        assert store.last_synced is None
        assert len(store.pages) == 1


def test_reload_swaps_the_time_along_with_the_pages(tmp_path: Path) -> None:
    live = make_store(tmp_path, None)
    live.replace_state_from(make_store(tmp_path, "2026-12-23T15:07:35+0100"))
    assert live.last_synced == SYNCED


def test_status_shows_time_and_flags_a_missed_night() -> None:
    fresh = sync_status(SYNCED, now=SYNCED + timedelta(hours=24))
    assert fresh is not None
    assert (fresh.text, fresh.stale) == ("Updated 23 Dec 2026, 15:07", False)

    late = sync_status(SYNCED, now=SYNCED + timedelta(days=3))
    assert late is not None
    assert (late.text, late.stale) == ("Not updated since 23 Dec 2026, 15:07", True)

    assert sync_status(None, now=SYNCED) is None
