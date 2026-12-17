from collections.abc import Awaitable, Callable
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
    paperless,
    receipt_suggestions,
    recurring,
    rules,
    securities,
    transactions,
    transfers,
)
from finance_overview.access import LocalAccessGuard
from finance_overview.config import DEFAULT_PORT, ImportLimits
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


class Health(BaseModel):
    status: Literal["ok"]


@api.get("/health")
def health() -> Health:
    return Health(status="ok")


def require_frontend(directory: Path) -> None:
    if not (directory / "index.html").is_file():
        raise FileNotFoundError(f"No frontend build in {directory}")


def create_app(
    frontend_dir: Path | None = None,
    port: int = DEFAULT_PORT,
    database: sa.Engine | None = None,
    tokens: paperless.TokenVault | None = None,
) -> FastAPI:
    """Create the API and, if a build directory is given, serve the frontend.

    The port is the one the app is reached on; other Host headers are rejected.
    Routes that need data exist only if a database is given; the Paperless
    routes also need the keyring entry of its token.
    """
    # The interactive API docs load their scripts from a CDN.
    app = FastAPI(
        title="Finance Overview",
        docs_url=None,
        redoc_url=None,
        telemetry=NO_TELEMETRY,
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
        app.include_router(securities.router, prefix=api.prefix)
        app.include_router(building_savings.router, prefix=api.prefix)
        app.include_router(backups.router, prefix=api.prefix)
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
