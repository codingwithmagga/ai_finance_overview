"""The API for development with live reload. It uses the demo data only."""

from contextlib import ExitStack

from fastapi import FastAPI

from finance_overview.__main__ import (
    backups_setup,
    prepare_storage,
    price_key_vault,
    profile_for,
    token_vault,
)
from finance_overview.main import create_app as create_main_app
from finance_overview.storage.database import claim

# Holds the demo data for as long as this process runs, so that no restore
# replaces it under the server.
_claims = ExitStack()


def create_app() -> FastAPI:
    _claims.enter_context(claim(profile_for(demo=True)))
    # The default port: the Vite server forwards to it.
    database = prepare_storage(demo=True)
    return create_main_app(
        database=database,
        tokens=token_vault(demo=True),
        backups_setup=backups_setup(demo=True),
        price_keys=price_key_vault(demo=True),
        schedule_backups=True,
        schedule_prices=True,
    )
