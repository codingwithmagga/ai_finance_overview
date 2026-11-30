from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.telemetry import TelemetryConfig
from pydantic import BaseModel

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


def create_app(frontend_dir: Path | None = None) -> FastAPI:
    """Create the API and, if a build directory is given, serve the frontend."""
    # The interactive API docs load their scripts from a CDN.
    app = FastAPI(
        title="Finance Overview",
        docs_url=None,
        redoc_url=None,
        telemetry=NO_TELEMETRY,
    )

    @app.middleware("http")
    async def add_security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    app.include_router(api)

    if frontend_dir is not None:
        if not (frontend_dir / "index.html").is_file():
            raise FileNotFoundError(f"No frontend build in {frontend_dir}")
        # Mounted last so that API routes take precedence.
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app
