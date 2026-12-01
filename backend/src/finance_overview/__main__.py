"""Start the application for everyday use: one command, one process."""

import argparse
import os
import socket
import threading
import urllib.request
import webbrowser
from collections.abc import Sequence
from datetime import date
from http.client import HTTPException
from pathlib import Path

import sqlalchemy as sa
import uvicorn

from finance_overview import demo as demo_data
from finance_overview.config import DEFAULT_PORT, DEMO_PORT, HOST, PORT_VARIABLE
from finance_overview.main import create_app, require_frontend
from finance_overview.storage import keys, profiles
from finance_overview.storage.database import open_database
from finance_overview.storage.errors import StorageError
from finance_overview.storage.schema import upgrade_schema

# Recognizes the app's own start page; matches frontend/index.html.
APP_TITLE = "<title>Finanzübersicht</title>"
MAX_PAGE_BYTES = 10_000
# The app runs from a source checkout, so the build sits next to the backend.
FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend" / "dist"


def read_port(default: int) -> int:
    value = os.environ.get(PORT_VARIABLE, str(default))
    if not (value.isascii() and value.isdigit() and 0 < int(value) <= 65535):
        raise SystemExit(f"{PORT_VARIABLE} must be a port number from 1 to 65535.")
    return int(value)


def is_running(url: str) -> bool:
    """Tell whether this application already answers at the local address."""
    # No proxy: the request must stay on this computer.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=2) as response:
            return APP_TITLE.encode() in response.read(MAX_PAGE_BYTES)
    except (OSError, HTTPException):
        return False


class BrowserServer(uvicorn.Server):
    """A server that opens the browser as soon as it accepts connections."""

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        await super().startup(sockets)
        if self.started:
            url = local_url(self.config.port)
            # In a thread: opening a browser may block the server.
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()


def local_url(port: int) -> str:
    return f"http://{HOST}:{port}/"


def prepare_storage(demo: bool) -> sa.Engine:
    """Open and update the database, so that a problem stops the start."""
    profile = profiles.demo_profile() if demo else profiles.real_profile()
    try:
        engine = open_database(profile, keys.SystemKeyStore())
        upgrade_schema(engine)
    except StorageError as error:
        raise SystemExit(str(error)) from error
    if demo:
        demo_data.fill_if_empty(engine, date.today())
    return engine


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="finance-overview")
    parser.add_argument(
        "--open-browser",
        action="store_true",
        help="open the app in the browser; do not start it a second time",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="use the separate demo database instead of the real data",
    )
    options = parser.parse_args(arguments)

    port = read_port(DEMO_PORT if options.demo else DEFAULT_PORT)
    if options.open_browser and is_running(local_url(port)):
        print("Die Finanzübersicht läuft bereits. Der Browser wird geöffnet.")
        webbrowser.open(local_url(port))
        return
    # Checked first: a start that cannot succeed should create no key.
    try:
        require_frontend(FRONTEND_DIR)
    except FileNotFoundError as error:
        raise SystemExit(
            f"{error}. Run 'npm ci' and 'npm run build' in frontend/ first."
        ) from error
    database = prepare_storage(demo=options.demo)
    app = create_app(FRONTEND_DIR, port=port, database=database)
    # No access log: request addresses will contain search terms.
    server_options = {"host": HOST, "port": port, "access_log": False}
    if options.open_browser:
        BrowserServer(uvicorn.Config(app, **server_options)).run()
    else:
        uvicorn.run(app, **server_options)


if __name__ == "__main__":
    main()
