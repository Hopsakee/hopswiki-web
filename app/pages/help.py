"""Help page: short, opinionated intro to Hopswiki for myself and future readers."""

from __future__ import annotations

from fasthtml.common import Div, FastHTML, H1, NotStr
from starlette.requests import Request
from starlette.responses import HTMLResponse

from app.components.layout import render_page
from app.config import Settings
from app.wiki import WikiStore

HELP_HTML = """
<p>Hopswiki is my personal cross-domain wiki. It spans three Library areas — my
private reading (<em>d1 Prive</em>), my work at WDODelta (<em>d5 WDODelta</em>),
and software / AI / development (<em>d6 Programming en Development</em>) — and
turns the underlying archive into a single navigable knowledge graph.</p>

<h2>Why it exists</h2>

<p>The Library archive holds the source documents: PDFs, YouTube transcripts,
clipped articles, the lot. The vault holds my own working notes. Neither of
those is a wiki. Hopswiki is the layer where the documents become connected — a
summary per source, a page per concept, comparisons where two sources disagree,
syntheses where they combine into something larger.</p>

<p>The point is not to re-read the documents. The point is to remember what
they said and how they relate.</p>

<h2>What is in here</h2>

<ul>
  <li><strong>Sources</strong> — one summary page per archived document, with key takeaways and outbound links.</li>
  <li><strong>Concepts</strong> — ideas, frameworks, recurring themes. Each concept gathers every mention across sources.</li>
  <li><strong>Entities</strong> — people, organizations, tools that appear repeatedly across the archive.</li>
  <li><strong>Comparisons</strong> — side-by-side analyses where two sources cover the same territory differently.</li>
  <li><strong>Syntheses</strong> — cross-source arguments and big-picture takes. The reason the wiki exists.</li>
</ul>

<h2>How to use it</h2>

<ol>
  <li><strong>Browse a folder</strong> — pick Sources / Concepts / Entities / Comparisons / Syntheses from the header. Sources can be narrowed down to books, podcasts, videos and so on.</li>
  <li><strong>Search</strong> — from any page; press <code>/</code> to jump to the field. You can narrow the results down by type and tag. Words may be in any order and half typed. Matches in the title come first, then tags and authors, then the text.</li>
  <li><strong>Follow the links</strong> — point at a link for a preview. Below every page are related pages and the pages that link to it.</li>
  <li><strong>Library</strong> — which documents are in the wiki, how completely they were read, and which still wait.</li>
  <li><strong>Open the original</strong> — copy the file name below the title of a source and search for it in the Library. Podcasts and videos only have a text file.</li>
  <li><strong>Covers</strong> — every source has one. The light color tells the type: cream for books, orange for podcasts, light blue for videos, yellow for everything else.</li>
  <li><strong>Sort by links</strong> — the pages with the most inbound or outbound links are the connective tissue of the graph.</li>
</ol>

<h2>How it is maintained</h2>

<p>The wiki is written by the Librarian skill (<code>_PKW_LIBRARIAN</code>) — not
by hand. Pages are markdown with YAML frontmatter; wikilinks resolve at render
time. A daily sync copies the pages here; the home page shows when. This browser is read-only. To add a
source, the source goes into the Library archive and the Librarian runs.</p>

<h2>Important to know</h2>

<ul>
  <li>This is a personal tool — not a publication, not a shared editing surface.</li>
  <li>Summaries are AI-assisted and may be wrong; the original document always wins.</li>
  <li>Links with a dotted line point at pages that have not been written yet — that is a feature, not a bug.</li>
</ul>
"""


def register(app: FastHTML, store: WikiStore, settings: Settings) -> None:

    @app.get("/help")
    def help_page(request: Request) -> HTMLResponse:
        return render_page(
            request, "Help",
            Div(H1("What is Hopswiki?"), Div(NotStr(HELP_HTML), cls="prose"), cls="reading"),
            default_dark=settings.dark_mode,
        )
