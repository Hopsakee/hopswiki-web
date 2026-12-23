# Contributing to Hopswiki Web

Thanks for your interest in contributing to Hopswiki Web.

## Important: This Is a Vibecoded Project

This project was vibecoded — built through AI-assisted development without manual code review of every line. It is a personal tool, not production software. Treat it accordingly: it may contain rough edges, unhandled edge cases, or unconventional patterns.

## Development Setup

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (not pip, poetry, or conda)
- A wiki directory with markdown files (see README.md for format)

### Getting Started

```bash
git clone https://github.com/Hopsakee/hopswiki-web.git
cd hopswiki-web
uv sync
uv run main.py
```

### Running with Custom Wiki Path

```bash
WIKI_PATH=/path/to/your/wiki uv run main.py
```

## Code Conventions

- **Python 3.12+** with type hints throughout
- **uv** for dependency management — never add dependencies via pip
- **Pathlib** for file operations
- Keep modules focused: pages in `app/pages/`, reusable UI in `app/components/`, data logic in `app/wiki.py`
- Use CSS variables (`var(--text)`, etc.) for theme-aware styling — never hardcode colors
- Test that changes work in both dark and light mode
- **No page may render a number of elements that scales with the size of the wiki.** This covers lists, tag clouds and anything else built in a loop over the wiki. Either:
  1. **Window it** with `paginate()` / `pagination_controls()` from `app/components/pagination.py`. Sort and filter run over the full dataset; only the window is rendered, so counts and order stay correct.
  2. **Cap it**, as the tag filter in `page_list.py` does: the 40 most common tags plus a field for any other.
- **Every page must work without JavaScript**, and nothing may load from another site.

## Making Changes

1. Create a branch: `git checkout -b your-feature`
2. Make your changes
3. Run `uv run pytest`, then `uv run main.py` and verify in the browser
4. Check both dark and light mode
5. Commit with a descriptive message
6. Push and open a pull request

## Architecture Overview

### Data Flow

1. `WikiStore.load()` reads all `.md` files from disk at startup
2. Frontmatter is parsed, wikilinks extracted, backlinks computed
3. All indexes (sorted pages, tag lists, stats) are precomputed once
4. Page handlers read from the store — no disk I/O per request

### Key Modules

| Module | Responsibility |
|--------|---------------|
| `app/wiki.py` | Data model, file parsing, indexing |
| `app/config.py` | Environment variable configuration |
| `app/server.py` | Puts the app together |
| `app/reload.py` | `POST /_reload` |
| `app/related.py` | Ranks related pages |
| `app/components/layout.py` | Page shell and header |
| `app/components/page_list.py` | Sortable/filterable page list |
| `app/components/markdown.py` | Markdown rendering with wikilink resolution |
| `app/components/cards.py` | Type label, tag link, page card |
| `app/static/` | Theme and styles (`app.css`), extras (`app.js`) |
| `app/pages/*.py` | Route handlers (one file per page) |

### Theming

All colors are CSS variables in `app/static/app.css`, under `[data-theme="dark"]` and `[data-theme="light"]`. The `theme` cookie decides which one the server sends.

## Reporting Issues

Open an issue on GitHub with:
- What you expected
- What happened instead
- Browser and OS
- Screenshot if it's a visual issue
