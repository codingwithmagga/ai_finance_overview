"""Start the application for everyday use: one command, one process."""

import argparse
import getpass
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
from finance_overview.automatic_backups import AutomaticBackups, PassphraseVault
from finance_overview.config import DEFAULT_PORT, DEMO_PORT, HOST, PORT_VARIABLE
from finance_overview.main import create_app, require_frontend
from finance_overview.paperless import TokenVault
from finance_overview.security_prices import PriceKeyVault
from finance_overview.storage import keys, profiles
from finance_overview.storage.backup import previous_database, restore_backup
from finance_overview.storage.database import claim, open_database
from finance_overview.storage.errors import AppRunning, StorageError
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


def profile_for(demo: bool) -> profiles.Profile:
    return profiles.demo_profile() if demo else profiles.real_profile()


def prepare_storage(demo: bool) -> sa.Engine:
    """Open and update the database, so that a problem stops the start."""
    try:
        engine = open_database(profile_for(demo), keys.SystemKeyStore())
        upgrade_schema(engine)
    except StorageError as error:
        raise SystemExit(str(error)) from error
    if demo:
        demo_data.fill_if_empty(engine, date.today())
    return engine


def token_vault(demo: bool) -> TokenVault:
    """The Paperless token of the same data set, next to its database key."""
    return TokenVault(keys.SystemKeyStore(), profile_for(demo).key_service)


def price_key_vault(demo: bool) -> PriceKeyVault:
    """The price service's key of the same data set, next to its database key."""
    return PriceKeyVault(keys.SystemKeyStore(), profile_for(demo).key_service)


def backups_setup(demo: bool) -> AutomaticBackups:
    """The backup passphrase of the same data set, next to its database key."""
    profile = profile_for(demo)
    return AutomaticBackups(
        PassphraseVault(keys.SystemKeyStore(), profile.key_service),
        profile.database.parent,
    )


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
    parser.add_argument(
        "--restore",
        metavar="FILE",
        type=Path,
        help="replace the data with a backup; the app must not be running",
    )
    options = parser.parse_args(arguments)
    if options.restore is not None:
        if options.open_browser:
            parser.error("--restore cannot be combined with --open-browser")
        restore(profile_for(options.demo), options.restore)
        return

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
    try:
        # Held while the server runs, so that no restore replaces the data.
        with claim(profile_for(options.demo)):
            serve(port, demo=options.demo, open_browser=options.open_browser)
    except AppRunning as error:
        raise SystemExit(str(error)) from error


def serve(port: int, demo: bool, open_browser: bool) -> None:
    database = prepare_storage(demo=demo)
    app = create_app(
        FRONTEND_DIR,
        port=port,
        database=database,
        tokens=token_vault(demo),
        backups_setup=backups_setup(demo),
        price_keys=price_key_vault(demo),
        schedule_backups=True,
        schedule_prices=True,
    )
    # No access log: request addresses will contain search terms.
    server_options = {"host": HOST, "port": port, "access_log": False}
    if open_browser:
        BrowserServer(uvicorn.Config(app, **server_options)).run()
    else:
        uvicorn.run(app, **server_options)


def restore(profile: profiles.Profile, source: Path) -> None:
    try:
        # Claimed before the prompt, so that a running app is reported before
        # the passphrase is typed and cannot start until the restore is done.
        with claim(profile) as claimed:
            passphrase = getpass.getpass("Passphrase der Sicherung: ")
            restore_backup(
                profile, keys.SystemKeyStore(), source, passphrase, claimed=claimed
            )
    except StorageError as error:
        raise SystemExit(str(error)) from error
    except OSError as error:
        # strerror names the kind of problem, never a path or stored data.
        raise SystemExit(
            f"Die Sicherung konnte nicht wiederhergestellt werden: {error.strerror}"
        ) from error
    print("Die Sicherung wurde wiederhergestellt.")
    previous = previous_database(profile)
    if previous.exists():
        print(f"Die bisherigen Daten liegen noch unter {previous}.")


if __name__ == "__main__":
    main()
