"""The API for development with live reload. It uses the demo data only."""

from fastapi import FastAPI

from finance_overview.__main__ import prepare_storage
from finance_overview.main import create_app as create_main_app


def create_app() -> FastAPI:
    # The default port: the Vite server forwards to it.
    return create_main_app(database=prepare_storage(demo=True))
