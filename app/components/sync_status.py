"""Shows when the wiki content was last synced."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from nicegui import ui

# The sync runs daily; past this age a run was missed.
STALE_AFTER = timedelta(hours=36)


@dataclass(frozen=True, slots=True)
class SyncStatus:
    text: str
    stale: bool


def sync_status(last_synced: datetime | None, now: datetime) -> SyncStatus | None:
    if last_synced is None:
        return None
    # Shown in the timezone of the machine that synced, not the server's UTC.
    when = f"{last_synced.day} {last_synced:%b %Y, %H:%M}"
    if now - last_synced > STALE_AFTER:
        return SyncStatus(f"Not updated since {when}", stale=True)
    return SyncStatus(f"Updated {when}", stale=False)


def sync_status_label(last_synced: datetime | None) -> None:
    status = sync_status(last_synced, datetime.now(timezone.utc))
    if status is None:
        return
    color = "var(--accent)" if status.stale else "var(--text-muted)"
    ui.label(status.text).style(f"color: {color}; font-size: 0.8rem; margin-top: -0.75rem")
