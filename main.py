import logging

import uvicorn

from app.config import load_settings
from app.server import create_app
from app.wiki import WikiStore


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = load_settings()
    store = WikiStore(settings.wiki_path)
    store.load()
    uvicorn.run(create_app(settings, store), host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
