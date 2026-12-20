import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from typing import Literal

import sqlalchemy as sa
from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from fastapi.telemetry import TelemetryConfig
from pydantic import BaseModel

from finance_overview import (
    accounts,
    automatic_backups,
    backups,
    building_savings,
    categories,
    contract_documents,
    contracts,
    csv_profiles,
    dashboard,
    documents,
    imports,
    missing_proof,
    net_worth,
    paperless,
    receipt_suggestions,
    recurring,
    rules,
    securities,
    transactions,
    transfers,
)
from finance_overview.access import LocalAccessGuard
from finance_overview.config import (
    AUTOMATIC_BACKUP_CHECK_SECONDS,
    DEFAULT_PORT,
    ImportLimits,
)
from finance_overview.request_size import RequestSizeLimit
from finance_overview.safe_errors import (
    describe_invalid_input,
    hide_unexpected_errors,
)

# The browser enforces that the page loads nothing from another host. Inline
# styles are allowed because MUI (Emotion) injects them at runtime.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}

# The app makes no network requests, whatever the environment variables say.
NO_TELEMETRY: TelemetryConfig = {
    "auto_configure": False,
    "tracing": False,
    "metrics": False,
    "logs": False,
    "operation_spans": False,
}

api = APIRouter(prefix="/api")
logger = logging.getLogger("uvicorn.error")


class Health(BaseModel):
    status: Literal["ok"]


@api.get("/health")
def health() -> Health:
    return Health(status="ok")


def require_frontend(directory: Path) -> None:
    if not (directory / "index.html").is_file():
        raise FileNotFoundError(f"No frontend build in {directory}")


def backup_schedule(
    database: sa.Engine, setup: automatic_backups.AutomaticBackups
) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    """Look whether an automatic backup is due at the start and then regularly."""

    async def check_regularly() -> None:
        while True:
            try:
                # In a thread: writing and checking a backup takes a while.
                await asyncio.to_thread(
                    automatic_backups.run_if_due, database, setup.vault
                )
            # The schedule must outlive one failed check; the message is left
            # out, as it may quote a path.
            except Exception as error:
                logger.error("Automatic backup check failed: %s", type(error).__name__)
            await asyncio.sleep(AUTOMATIC_BACKUP_CHECK_SECONDS)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        task = asyncio.create_task(check_regularly())
        try:
            yield
        finally:
            task.cancel()

    return lifespan


def create_app(
    frontend_dir: Path | None = None,
    port: int = DEFAULT_PORT,
    database: sa.Engine | None = None,
    tokens: paperless.TokenVault | None = None,
    backups_setup: automatic_backups.AutomaticBackups | None = None,
    *,
    schedule_backups: bool = False,
) -> FastAPI:
    """Create the API and, if a build directory is given, serve the frontend.

    The port is the one the app is reached on; other Host headers are rejected.
    Routes that need data exist only if a database is given; the Paperless
    routes also need the keyring entry of its token, and the automatic backups
    the entry of their passphrase. With `schedule_backups`, the app writes due
    automatic backups while it runs.
    """
    lifespan = None
    if schedule_backups:
        if database is None or backups_setup is None:
            raise ValueError("scheduled backups need a database and their setup")
        lifespan = backup_schedule(database, backups_setup)
    # The interactive API docs load their scripts from a CDN.
    app = FastAPI(
        title="Finance Overview",
        docs_url=None,
        redoc_url=None,
        telemetry=NO_TELEMETRY,
        lifespan=lifespan,
    )

    app.add_exception_handler(RequestValidationError, describe_invalid_input)
    # The middleware added last runs first: the security headers also cover
    # rejected requests and errors.
    app.add_middleware(RequestSizeLimit, max_bytes=ImportLimits().max_request_bytes)
    app.middleware("http")(hide_unexpected_errors)
    app.add_middleware(LocalAccessGuard, port=port)

    @app.middleware("http")
    async def add_security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    app.include_router(api)
    if database is not None:
        app.state.database = database
        app.include_router(accounts.router, prefix=api.prefix)
        app.include_router(imports.router, prefix=api.prefix)
        app.include_router(csv_profiles.router, prefix=api.prefix)
        app.include_router(transactions.router, prefix=api.prefix)
        app.include_router(categories.router, prefix=api.prefix)
        app.include_router(rules.router, prefix=api.prefix)
        app.include_router(transfers.router, prefix=api.prefix)
        app.include_router(recurring.router, prefix=api.prefix)
        app.include_router(contracts.router, prefix=api.prefix)
        app.include_router(dashboard.router, prefix=api.prefix)
        app.include_router(net_worth.router, prefix=api.prefix)
        app.include_router(securities.router, prefix=api.prefix)
        app.include_router(building_savings.router, prefix=api.prefix)
        app.include_router(backups.router, prefix=api.prefix)
        if backups_setup is not None:
            app.state.automatic_backups = backups_setup
            app.include_router(backups.automatic, prefix=api.prefix)
        app.include_router(missing_proof.router, prefix=api.prefix)
        if tokens is not None:
            app.state.tokens = tokens
            app.include_router(paperless.router, prefix=api.prefix)
            app.include_router(documents.router, prefix=api.prefix)
            app.include_router(receipt_suggestions.router, prefix=api.prefix)
            app.include_router(contract_documents.router, prefix=api.prefix)

    if frontend_dir is not None:
        require_frontend(frontend_dir)
        # Mounted last so that API routes take precedence.
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app
