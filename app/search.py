"""Search ranking: which pages match a query, best first."""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.wiki import WikiPage

# Shorter words also occur inside unrelated ones ("ai" in "main"), so they only
# match at the start of a word.
_MIN_INSIDE = 4
_MAX_NEAR = 20
# A near match must cover at least this share of the query, by word rarity.
_MIN_NEAR = 0.4


@dataclass(slots=True, frozen=True)
class SearchResults:
    pages: list[WikiPage]
    # False: no page has every word, so these only come close.
    complete: bool = True


def fold(text: str) -> str:
    """Lowercase words without accents or punctuation, with a space around each."""
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return f" {' '.join(re.findall(r'[^\W_]+', plain))} "


def _word_score(word: str, page: WikiPage) -> float:
    """Where a word is found counts most. The last word may be half typed."""
    start = f" {word}"
    whole = f" {word} "
    inside = len(word) >= _MIN_INSIDE
    for text, points in ((page.search_title, 10.0), (page.search_meta, 6.0)):
        if whole in text:
            return points
        if start in text:
            return points * 0.8
        if inside and word in text:
            return points * 0.4
    if count := page.search_body.count(start):
        return 1 + min(count, 20) / 10
    return 0.5 if inside and word in page.search_body else 0.0


def _phrase_score(phrase: str, page: WikiPage) -> float:
    if page.search_title.startswith(phrase):
        return 15
    if phrase in page.search_title:
        return 10
    return 3 if phrase in page.search_body else 0


def search_pages(query: str, pages: Sequence[WikiPage]) -> SearchResults:
    words = list(dict.fromkeys(fold(query).split()))
    if not words:
        return SearchResults([])
    phrase = fold(query).rstrip()

    scored = [(page, [_word_score(w, page) for w in words]) for page in pages]
    ranked = [
        (sum(scores) / len(words) + _phrase_score(phrase, page), page)
        for page, scores in scored if all(scores)
    ]
    complete = bool(ranked)
    if not complete:
        ranked = _near_matches(scored)
    ranked.sort(key=lambda r: (-r[0], len(r[1].title), r[1].url))
    return SearchResults(
        [page for _, page in ranked[:None if complete else _MAX_NEAR]], complete)


def _near_matches(
    scored: list[tuple[WikiPage, list[float]]],
) -> list[tuple[float, WikiPage]]:
    """Pages with some of the words. Rare words count more than common ones.

    A word found nowhere, such as a typo, does not count at all.
    """
    found = [sum(1 for s in column if s) for column in zip(*(s for _, s in scored))]
    rarity = [math.log(1 + len(scored) / n) if n else 0.0 for n in found]
    total = sum(rarity)
    near = []
    for page, scores in scored:
        covered = sum(r for r, s in zip(rarity, scores) if s)
        if total and covered / total >= _MIN_NEAR:
            near.append((sum(r * s for r, s in zip(rarity, scores)), page))
    return near
