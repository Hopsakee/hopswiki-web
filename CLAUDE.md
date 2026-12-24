# CLAUDE.md

Guidance for Claude Code (claude.ai/code) when working in this repository.

## Commands

```bash
uv sync              # Install dependencies
uv run main.py       # Start dev server at http://localhost:8082
uv run pytest        # Run tests

# With a custom wiki path
WIKI_PATH=/path/to/wiki uv run main.py

# Docker
docker build -t hopswiki-web .
docker run -p 8082:8080 -v /path/to/wiki:/app/data/wiki:ro -e WIKI_PATH=/app/data/wiki hopswiki-web
```

## Architecture

FastHTML web app (Python 3.12) that reads a local
directory of markdown files with YAML frontmatter and serves them as a wiki
with cross-references. Sibling of `pkw-web`; same data-layer code, personal
theme instead of WDODelta theme.

### Data flow

1. `WikiStore.load()` scans the five wiki folders (`entities/`, `concepts/`, `sources/`, `comparisons/`, `syntheses/`), parses frontmatter + wikilinks, computes backlinks, and precomputes all indexes **once at startup**.
2. Page handlers read from the in-memory store — no disk I/O per request.
3. `render_wiki_markdown()` turns `[[slug]]`, `[[folder/slug]]` and `[[slug|display]]` into links at render time. `WikiStore.resolve_slug()` decides what a link means; use it everywhere.
4. `related_pages()` ranks the "Read next" suggestions.
5. `app/covers.py` recolors book covers at load time; `app/components/cover.py`
   draws one for every other source, in SVG and CSS. Only books use their own
   cover, and an unusable one (missing, broken, blank) gets a drawn one too.
6. `app/search.py` ranks search results. Pages carry text prepared by `fold()` at load time; prepare queries the same way.

### Pages

`app/server.py` builds the app. Each module under `app/pages/` exports
`register(app, store, settings)`. Handlers return `render_page(...)`, a complete
HTML document from `app/components/layout.py`.

- **State lives in the URL** (`?tag=`, `?sort=`, `?page=`, `?q=`), so back,
  bookmarks and sharing work. There are no sessions.
- **Every page works without JavaScript.** `app/static/app.js` only adds extras:
  theme toggle, link previews, live search, the title in the side column.
- **Nothing loads from a CDN.** FastHTML's default headers are off for that
  reason, which also means `htmx` is not available.

### Theming

All colors live in CSS custom properties in `app/static/app.css`, under
`[data-theme="dark"]` (default) and `[data-theme="light"]`. The choice is kept
in the `theme` cookie, so the server sends the right theme at once.

The palette is personal — `PAI/USER/UIDESIGNSTYLE.md`. Warm dark backgrounds
(`#0e0c0a` ... `#1a1612`), serif headings (`Georgia`, `Instrument Serif`,
`Playfair Display`), sharp 0–2px corners, flat surfaces (no `box-shadow`, no
`linear-gradient`), low contrast.

Accent colors lifted from the UIDESIGNSTYLE named palette:

| Use | Hex | rgb |
|---|---|---|
| accent (amber/burnt orange) | `#f46a25` | `rgb(244, 106, 37)` |
| accent hover (teal) | `#28a197` | `rgb(40, 161, 151)` |
| active tag (magenta) | `#801650` | `rgb(128, 22, 80)` |
| source badge (violet) | `#a285d1` | `rgb(162, 133, 209)` |
| synthesis badge (sky) | `#6bbce6` | `rgb(107, 188, 230)` |

Covers have their own colors, `--cover-*`, the same in both themes: dark blue is
always the main color and one light color tells the type. `SCALE` in
`app/covers.py` repeats three of them; a test checks that they match.

No WDODelta brand colors anywhere — those are reserved for `pkw-web`.

## Conventions

- **uv only** — never `pip`. Personal-script substrate is Python + uv.
- **CSS variables for all colors** — never hardcode a hex outside the two theme blocks and `:root`; reference `var(--*)`.
- **Test both dark and light mode** after any visual change.
- **Type hints** throughout.
- **Pathlib** for file operations.
- Pages live in `app/pages/`, reusable UI in `app/components/`, data logic in `app/wiki.py`.
- Default port `8082` (avoid colliding with `pkw-web`'s 8081).

## Deployment

Designed to run on the Hetzner VM (`hopsakee-server`) behind Caddy + Authelia.
Wiki data mounted read-only. Config goes at
`~/hopsakee-server/config/hopswiki-web/`. Deploy via `deploy.sh`.

## Refresh Contract — sync, then reload

`WikiStore.load()` runs at process startup and on `/_reload`. New files in the
bind mount stay invisible until one of those happens.

`sync-wiki.sh` does both steps: rsync the vault to the server, then trigger the
reload. launchd runs it daily at 04:30 and at login on the Mac that holds the
vault. `deploy/sync/install.sh` installs it as a copy in
`~/.config/hopswiki-sync/`, so **re-run the installer after changing
`sync-wiki.sh`, `askpass.sh`, `library-list.py` or `library-covers.py`**. Log: `~/Library/Logs/hopswiki-sync/sync.log`.

- The SSH key is restricted to `deploy/sync/server-gate.sh`, installed on the
  server as `~/bin/hopswiki-sync-gate`. It matches the rsync command literally:
  changing rsync flags means updating the gate on the server too.
- The key's passphrase lives in the macOS login Keychain, and only `askpass.sh`
  knows that. Do not use `ssh-add --apple-use-keychain`: that store is closed
  while the screen is locked. A locked Keychain, or any other failure, sends an
  ntfy notification. `deploy/sync/new-key.sh` makes a new key.
- `library-list.py` lists the Library documents without a wiki page. It must run
  on the Python 3.9 of macOS, standard library only, never from inside the
  Library. Its rules follow the Librarian's `UningestedBases.py`; change both
  together. Its output `.library.json` travels along for `/library`. If the
  script fails, the previous list is sent and a notification follows.
- `library-covers.py` copies the covers in use to `.covers`, which travels along
  too. Same rules: Python 3.9, standard library, never from inside the Library.
  Others can write to the Library, so it follows no links and copies only real
  JPEG and PNG files.
- `.last-sync` travels along with the pages; the home page shows it and flags
  it after 36 hours.

A `/_reload` endpoint avoids the container restart:

```bash
curl -fsS -X POST -H "X-Reload-Token: $RELOAD_TOKEN" \
  https://hopswiki.hopsakee.top/_reload
```

The handler rebuilds the wiki store into a fresh `WikiStore`, then atomically
swaps the in-memory state on the live store. On `load()` failure the previous
state is left untouched and the endpoint returns 500. Success returns JSON
with `status`, `pages`, `delta`, `elapsed_ms`, and `loaded_at`.

**Operator note:** `RELOAD_TOKEN` MUST be set in the deployed env (e.g. the
`hopswiki-web` compose `environment:` block on the Hetzner VM). When unset
the endpoint returns 503 on every call. Tokens shorter than 16 chars trigger
a startup warning. The token is read at startup and stripped of surrounding
whitespace; `X-Reload-Token` header is compared via `hmac.compare_digest`.

**Authelia note:** the public URL is gated by Authelia, so an external `curl`
hits its redirect first. The sync therefore calls `/_reload` from inside the
container, through the server gate.

## Vibecoded

This project was AI-assisted without line-by-line manual review. It is a
personal tool, not production software.
