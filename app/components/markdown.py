"""Render wiki markdown to HTML, with [[wikilinks]] resolved to real links."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from html import escape
from typing import TYPE_CHECKING

from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML
from markdown_it.rules_inline import StateInline

from app.wiki import WIKILINK_RE

if TYPE_CHECKING:
    from app.wiki import WikiStore

_EMBED = re.compile(r"!\[\[[^\]]*\]\]")
_CALLOUT = re.compile(r"^([ \t]*(?:>[ \t]*)+)\[!(\w+)\][+-]?[ \t]*(.*)$", re.MULTILINE)

# Pages are partly hard-wrapped at about 90 characters. A line this short did
# not hit that limit, so its line end was meant ("Author: …" lists).
_WRAPPED_FROM = 60


@dataclass(frozen=True, slots=True)
class Heading:
    level: int
    text: str
    anchor: str


@dataclass(frozen=True, slots=True)
class Rendered:
    html: str
    headings: list[Heading]


def _wikilink(state: StateInline, silent: bool) -> bool:
    embed = _EMBED.match(state.src, state.pos)
    if embed:
        # Only covers are embedded, and app/components/cover.py shows those.
        state.pos = embed.end()
        return True
    m = WIKILINK_RE.match(state.src, state.pos)
    if not m:
        return False
    if not silent:
        token = state.push("wikilink", "", 0)
        token.meta = {"target": m[1].strip(), "text": m[2]}
    state.pos = m.end()
    return True


def _render_wikilink(self: RendererHTML, tokens, idx, options, env) -> str:
    target, text = tokens[idx].meta["target"], tokens[idx].meta["text"]
    resolved = env["store"].resolve_slug(target)
    if resolved:
        page = env["store"].get_page(*resolved)
        label = text or page.title
        return f'<a href="{escape(page.url)}" class="wikilink" data-preview>{escape(label)}</a>'
    label = text or target.replace("-", " ")
    return f'<span class="no-page" title="No page for this yet">{escape(label)}</span>'


def _render_softbreak(self: RendererHTML, tokens, idx, options, env) -> str:
    line = 0
    for t in reversed(tokens[:idx]):
        if t.type in ("softbreak", "hardbreak"):
            break
        line += len(t.content or (t.meta or {}).get("target", ""))
    return "<br>\n" if line < _WRAPPED_FROM else "\n"


def _render_link_open(self: RendererHTML, tokens, idx, options, env) -> str:
    if str(tokens[idx].attrs.get("href", "")).startswith(("http://", "https://")):
        tokens[idx].attrSet("rel", "noopener noreferrer")
        tokens[idx].attrSet("class", "external")
    return self.renderToken(tokens, idx, options, env)


def _build() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False, "linkify": True})
    md.enable(["table", "strikethrough", "linkify"])
    # Only link what is written as an address; "main.py" is not a website.
    md.linkify.set({"fuzzy_link": False, "fuzzy_email": False})
    md.inline.ruler.before("link", "wikilink", _wikilink)
    md.add_render_rule("wikilink", _render_wikilink)
    md.add_render_rule("softbreak", _render_softbreak)
    md.add_render_rule("link_open", _render_link_open)
    return md


_MD = _build()


def _plain(token) -> str:
    out = []
    for t in token.children or []:
        if t.type == "wikilink":
            out.append(t.meta["text"] or t.meta["target"].replace("-", " "))
        elif t.type in ("text", "code_inline"):
            out.append(t.content)
    return "".join(out).strip()


def _anchor(text: str, used: set[str]) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-") or "section"
    anchor, n = base, 2
    while anchor in used:
        anchor, n = f"{base}-{n}", n + 1
    used.add(anchor)
    return anchor


def render_wiki_markdown(content: str, store: WikiStore, title: str = "") -> Rendered:
    """`title`: a leading H1 is the page title again, which the page already shows."""
    content = _CALLOUT.sub(lambda m: f"{m[1]}**{m[3] or m[2].title()}**\n{m[1]}", content)
    tokens = _MD.parse(content, {})
    if title and len(tokens) > 2 and tokens[0].type == "heading_open" and tokens[0].tag == "h1":
        tokens = tokens[3:]
    headings: list[Heading] = []
    used: set[str] = set()
    for i, token in enumerate(tokens):
        if token.type == "heading_open":
            text = _plain(tokens[i + 1])
            anchor = _anchor(text, used)
            token.attrSet("id", anchor)
            headings.append(Heading(int(token.tag[1]), text, anchor))
    html = _MD.renderer.render(tokens, _MD.options, {"store": store})
    html = html.replace("<table>", '<div class="table-scroll"><table>').replace("</table>", "</table></div>")
    return Rendered(re.sub(r"<p>\s*</p>\n?", "", html), headings)
