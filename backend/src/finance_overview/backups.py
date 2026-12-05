"""Backup API: download an encrypted backup of the data while the app runs."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Request, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from finance_overview.config import (
    BACKUP_MAX_PASSPHRASE_LENGTH,
    BACKUP_MIN_PASSPHRASE_LENGTH,
)
from finance_overview.storage.backup import create_backup


def _usable(value: str) -> str:
    # Kept as typed, spaces included: it must work again when restoring.
    if not value.isprintable() or not value.strip():
        raise ValueError("Unusable passphrase")
    return value


Passphrase = Annotated[
    str,
    StringConstraints(
        min_length=BACKUP_MIN_PASSPHRASE_LENGTH,
        max_length=BACKUP_MAX_PASSPHRASE_LENGTH,
    ),
    AfterValidator(_usable),
]


class BackupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    passphrase: Passphrase


router = APIRouter(prefix="/backup")


@router.post("")
def download_backup(body: BackupRequest, request: Request) -> Response:
    content = create_backup(request.app.state.database, body.passphrase)
    file_name = f"finanzuebersicht-{date.today().isoformat()}.backup"
    return Response(
        content,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{file_name}"',
            "Cache-Control": "no-store",
        },
    )
