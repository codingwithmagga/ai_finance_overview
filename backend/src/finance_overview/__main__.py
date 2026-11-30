"""Start the application for everyday use: one command, one process."""

import os
from pathlib import Path

import uvicorn

from finance_overview.main import create_app

# Deliberately not configurable: the app must never be reachable from a network.
HOST = "127.0.0.1"
DEFAULT_PORT = 8000
PORT_VARIABLE = "FINANCE_OVERVIEW_PORT"
# The app runs from a source checkout, so the build sits next to the backend.
FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend" / "dist"


def read_port() -> int:
    value = os.environ.get(PORT_VARIABLE, str(DEFAULT_PORT))
    if not (value.isascii() and value.isdigit() and 0 < int(value) <= 65535):
        raise SystemExit(f"{PORT_VARIABLE} must be a port number from 1 to 65535.")
    return int(value)


def main() -> None:
    port = read_port()
    try:
        app = create_app(FRONTEND_DIR)
    except FileNotFoundError as error:
        raise SystemExit(
            f"{error}. Run 'npm ci' and 'npm run build' in frontend/ first."
        ) from error
    uvicorn.run(app, host=HOST, port=port)


if __name__ == "__main__":
    main()
