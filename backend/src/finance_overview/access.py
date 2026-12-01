"""Only pages of this app, opened on this computer, may use it."""

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from finance_overview.config import LOCAL_HOST_NAMES

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
POLICY_VIOLATION = 1008


class LocalAccessGuard:
    """Reject foreign Host headers, and foreign origins that change state.

    The Host check stops other websites that point their own domain at this
    computer (DNS rebinding). The Origin check stops other websites that send
    requests to the app.
    """

    def __init__(self, app: ASGIApp, port: int) -> None:
        self.app = app
        self.hosts = frozenset(f"{name}:{port}" for name in LOCAL_HOST_NAMES)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        hosts = headers.getlist("host")
        if len(hosts) != 1 or hosts[0] not in self.hosts:
            await self.reject(scope, receive, send, 400, "invalid_host")
            return
        # A WebSocket can change state, so it always needs the origin.
        changes_state = (
            scope["type"] == "websocket" or scope["method"] not in SAFE_METHODS
        )
        if changes_state and headers.getlist("origin") != [f"http://{hosts[0]}"]:
            await self.reject(scope, receive, send, 403, "invalid_origin")
            return
        await self.app(scope, receive, send)

    async def reject(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        status: int,
        detail: str,
    ) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": POLICY_VIOLATION})
            return
        response = JSONResponse({"detail": detail}, status_code=status)
        await response(scope, receive, send)
