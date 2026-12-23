"""Rank which pages are most related to a given page."""

from __future__ import annotations

import math
from collections import Counter

from app.wiki import WikiPage, WikiStore

_LINK, _TAG = 1.0, 0.35


def _neighbours(page: WikiPage, store: WikiStore) -> set[str]:
    out = {s for s in page.outlinks if store.resolve_slug(s)}
    return (out | set(page.backlinks)) - {page.slug}


def related_pages(page: WikiPage, store: WikiStore, limit: int = 6) -> list[WikiPage]:
    """Direct links count, and so does what two pages have in common.

    A shared neighbour or tag weighs less the more pages it touches: two pages
    that both link to a hub say little about each other.
    """
    def get(slug: str) -> WikiPage:
        return store.get_page(*store.resolve_slug(slug))

    score: Counter[str] = Counter()
    direct = _neighbours(page, store)
    for slug in direct:
        score[slug] += _LINK
        if slug in page.backlinks and slug in page.outlinks:
            score[slug] += _LINK
        around = _neighbours(get(slug), store)
        for other in around - {page.slug}:
            score[other] += 1 / math.log(2 + len(around))
    for tag in page.tags:
        tagged = store.pages_with_tag(tag)
        if 1 < len(tagged) <= 60:
            for other in tagged:
                if other.slug != page.slug:
                    score[other.slug] += _TAG / math.log(1 + len(tagged))
    best = sorted(score, key=lambda s: (-score[s], s))[:limit]
    return [get(s) for s in best]
