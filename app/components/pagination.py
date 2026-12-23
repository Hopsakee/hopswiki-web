"""Bounded lists: show one window of a long list, with true totals."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from fasthtml.common import A, Nav, Span

#: Items per window.
PAGE_SIZE = 50


@dataclass(frozen=True)
class Window[T]:
    """One slice of a longer list, plus the numbers that describe it.

    `total` is always the length of the *full* list, never of `items`.
    """

    items: list[T]
    index: int
    total: int

    @property
    def first(self) -> int:
        """0-based offset of this window's first item within the full list."""
        return self.index * PAGE_SIZE

    @property
    def last_index(self) -> int:
        return max(0, (self.total - 1) // PAGE_SIZE)

    @property
    def paged(self) -> bool:
        """True when the full list does not fit in a single window."""
        return self.total > PAGE_SIZE

    def summary(self, noun: str) -> str:
        """e.g. `1383 pages · showing 1–50`, or just `45 pages` when unpaged."""
        if not self.paged:
            return f"{self.total} {noun}"
        return (
            f"{self.total} {noun} · "
            f"showing {self.first + 1}–{self.first + len(self.items)}"
        )


def paginate[T](items: list[T], page: int) -> Window[T]:
    """Slice `items` to the `page`-th window, clamping `page` into range.

    A bookmarked `?page=70` can outlive the pages it pointed at; it then shows
    the last window instead of nothing.
    """
    last = max(0, (len(items) - 1) // PAGE_SIZE)
    index = max(0, min(page, last))
    return Window(items[index * PAGE_SIZE:(index + 1) * PAGE_SIZE], index, len(items))


def page_number(raw: str | None) -> int:
    """0-based index from the 1-based `page` in a URL; nonsense means the first."""
    return max(0, int(raw) - 1) if raw and raw.isascii() and raw.isdigit() and len(raw) < 7 else 0


def pagination_controls(window: Window, url: Callable[[int], str]) -> Nav | None:
    """`url` turns a 1-based page number into a link."""
    if not window.paged:
        return None
    here, last = window.index + 1, window.last_index + 1

    def step(label: str, target: int, enabled: bool):
        return A(label, href=url(target)) if enabled else Span(label, aria_disabled="true")

    return Nav(
        step("First", 1, here > 1), step("Previous", here - 1, here > 1),
        Span(f"Page {here} of {last}", cls="position"),
        step("Next", here + 1, here < last), step("Last", last, here < last),
        aria_label="Pages", cls="pager",
    )
