"""The API for development with live reload. It uses the demo data only."""

from contextlib import ExitStack

from fastapi import FastAPI

from finance_overview.__main__ import prepare_storage, profile_for, token_vault
from finance_overview.main import create_app as create_main_app
from finance_overview.storage.database import claim

# Holds the demo data for as long as this process runs, so that no restore
# replaces it under the server.
_claims = ExitStack()


def create_app() -> FastAPI:
    _claims.enter_context(claim(profile_for(demo=True)))
    # The default port: the Vite server forwards to it.
    return create_main_app(
        database=prepare_storage(demo=True), tokens=token_vault(demo=True)
    )
