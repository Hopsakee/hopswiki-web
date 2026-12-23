"""Sorting that can be reversed, with the choice in the URL."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from fasthtml.common import A, Div, Span
from starlette.requests import Request


@dataclass(frozen=True, slots=True)
class SortOption:
    label: str
    key: Callable[[Any], Any]  # None means unknown
    up: str
    down: str
    descending: bool = False  # the direction you get first


@dataclass(frozen=True, slots=True)
class Sorting:
    options: Mapping[str, SortOption]
    name: str
    reverse: bool

    @classmethod
    def from_request(cls, request: Request, options: Mapping[str, SortOption]) -> Sorting:
        """The first option is the default, also when the URL holds nonsense."""
        name = request.query_params.get("sort", "")
        return cls(options, name if name in options else next(iter(options)),
                   request.query_params.get("order") == "reverse")

    def params(self) -> list[tuple[str, str]]:
        """What the URL needs; defaults are left out."""
        params = [("sort", self.name)] if self.name != next(iter(self.options)) else []
        return [*params, ("order", "reverse")] if self.reverse else params

    def apply[T](self, items: list[T], tie: Callable[[T], Any]) -> list[T]:
        """`tie` must differ per item: a tie that resolves differently on the
        next page would show an item twice, or not at all."""
        option = self.options[self.name]
        ordered = sorted(items, key=tie)
        known = [i for i in ordered if option.key(i) is not None]
        unknown = [i for i in ordered if option.key(i) is None]
        # Unknown stays last in both directions.
        return sorted(known, key=option.key, reverse=option.descending != self.reverse) + unknown

    def bar(self, url: Callable[[Sorting], str]) -> Div:
        option = self.options[self.name]
        down = option.descending != self.reverse
        now, other = (option.down, option.up) if down else (option.up, option.down)
        return Div(
            Span("Sort by", cls="label"),
            *(A(o.label, href=url(Sorting(self.options, name, False)),
                aria_current="true" if name == self.name else None)
              for name, o in self.options.items()),
            A(Span("↓ " if down else "↑ ", aria_hidden="true"), now,
              href=url(Sorting(self.options, self.name, not self.reverse)),
              title=f"Change to {other}", aria_label=f"Order: {now}. Change to {other}",
              cls="direction"),
            cls="sorts",
        )


def date_key(raw: str) -> str | None:
    """Sortable day from a date in a page; None when it is not a date."""
    day = raw[:10]
    digits = day.replace("-", "")
    return day if len(day) == 10 and digits.isascii() and digits.isdigit() else None
