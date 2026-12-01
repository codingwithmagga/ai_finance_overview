"""Error responses and log entries that never contain request or stored data."""

import logging
import traceback
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("uvicorn.error")


async def hide_unexpected_errors(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    try:
        return await call_next(request)
    # The one place that catches everything: the error is reported, but its
    # message, which may quote data, is left out.
    except Exception as error:
        logger.error(
            "Unhandled %s\n%s",
            type(error).__name__,
            "".join(traceback.format_tb(error.__traceback__)),
        )
        return JSONResponse({"detail": "internal_error"}, status_code=500)


async def describe_invalid_input(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    """Say which field is wrong without repeating what was sent."""
    problems = [
        # The last part of this location is a field name that the client made up.
        {
            "loc": e["loc"][:-1] if e["type"] == "extra_forbidden" else e["loc"],
            "type": e["type"],
        }
        for e in error.errors()
    ]
    return JSONResponse({"detail": problems}, status_code=422)
