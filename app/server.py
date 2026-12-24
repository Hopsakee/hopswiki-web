"""Puts the app together."""

from __future__ import annotations

import secrets

from fasthtml.common import A, Div, FastHTML, H1, P
from starlette.requests import Request
from starlette.responses import HTMLResponse
from starlette.staticfiles import StaticFiles

from app import reload
from app.components.layout import STATIC_DIR, render_page
from app.config import Settings
from app.pages import cover, folder, help, home, library, page, search
from app.wiki import WikiStore


def create_app(settings: Settings, store: WikiStore) -> FastHTML:
    def not_found(request: Request, exc: Exception) -> HTMLResponse:
        return render_page(
            request, "Not found",
            Div(H1("Page not found"),
                P("There is no page here (yet). Search above, or go to the ",
                  A("home page", href="/"), "."), cls="narrow"),
            status_code=404, default_dark=settings.dark_mode,
        )

    app = FastHTML(
        default_hdrs=False,  # those load scripts from a CDN; we serve our own
        sess_cls=None,       # no sessions: the only state is the theme cookie
        # Unused without sessions, but left out FastHTML writes a key file to
        # the working directory, which is read-only in the container.
        secret_key=secrets.token_hex(),
        exception_handlers={404: not_found},
    )
    app.mount("/static", StaticFiles(directory=STATIC_DIR))
    for module in (home, search, help, folder, page, cover, reload, library):
        module.register(app, store, settings)
    return app
