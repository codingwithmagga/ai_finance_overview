"""How files reach the API, and how unreadable ones are refused.

Files arrive as base64 inside JSON: they stay in memory. A multipart upload would
write larger files unencrypted to a temporary directory.
"""

import base64
import binascii
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from typing import Annotated

from fastapi import HTTPException
from pydantic import BeforeValidator, Field

from finance_overview.statements import StatementFileError


def _decode(value: object) -> bytes:
    if not isinstance(value, str):
        raise ValueError("Not base64")
    try:
        return base64.b64decode(value, validate=True)
    except binascii.Error:
        raise ValueError("Not base64") from None


# The size is bounded by the request limit and by the parsers.
FileContent = Annotated[bytes, BeforeValidator(_decode), Field(min_length=1)]


@contextmanager
def invalid_file_errors() -> Iterator[None]:
    try:
        yield
    except StatementFileError as error:
        # Problem and location only: neither quotes the file.
        detail = {
            "code": "invalid_file",
            "problem": error.problem,
            "location": asdict(error.location),
        }
        raise HTTPException(422, detail) from None
