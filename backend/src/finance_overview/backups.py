"""Backup API: download an encrypted backup, and set up automatic ones."""

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from finance_overview import automatic_backups as auto
from finance_overview.accounts import DatabaseSession
from finance_overview.config import (
    AUTOMATIC_BACKUP_MAX_KEEP,
    BACKUP_MAX_PASSPHRASE_LENGTH,
    BACKUP_MIN_PASSPHRASE_LENGTH,
)
from finance_overview.storage.backup import create_backup
from finance_overview.storage.errors import KeyringUnavailable

# Paths longer than this are refused before they reach the file system.
MAX_FOLDER_LENGTH = 4096


def _usable(value: str) -> str:
    # Kept as typed, spaces included: it must work again when restoring.
    if not value.isprintable() or not value.strip():
        raise ValueError("Unusable passphrase")
    return value


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("Control characters are not allowed")
    return value


Passphrase = Annotated[
    str,
    StringConstraints(
        min_length=BACKUP_MIN_PASSPHRASE_LENGTH,
        max_length=BACKUP_MAX_PASSPHRASE_LENGTH,
    ),
    AfterValidator(_usable),
]

Folder = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=MAX_FOLDER_LENGTH),
    AfterValidator(_printable),
]


class BackupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    passphrase: Passphrase


class AutomaticSettingsChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    folder: Folder | None
    interval: auto.Interval
    keep: Annotated[int, Field(ge=1, le=AUTOMATIC_BACKUP_MAX_KEEP)]
    # Left out to keep the stored one.
    passphrase: Passphrase | None = None


class AutomaticBackupView(BaseModel):
    """The settings and how the runs went; never the passphrase."""

    enabled: bool
    folder: str | None
    interval: auto.Interval
    keep: int
    passphrase_stored: bool
    last_backup_at: datetime | None
    # Only the name, which the app chose; the folder is shown above.
    last_backup_file: str | None
    current_at: datetime | None
    last_attempt_at: datetime | None
    last_problem: auto.Problem | None
    # No current backup for longer than two intervals.
    stale: bool
    # A disk failure would take the backups along with the data.
    same_filesystem: bool


router = APIRouter(prefix="/backup")

REFUSAL_STATUS = {auto.Problem.KEYRING_UNAVAILABLE: 503}


def automatic_backups(request: Request) -> auto.AutomaticBackups:
    return request.app.state.automatic_backups


Setup = Annotated[auto.AutomaticBackups, Depends(automatic_backups)]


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


automatic = APIRouter(prefix="/backup/automatic")


@automatic.get("")
def read_automatic(session: DatabaseSession, setup: Setup) -> AutomaticBackupView:
    return _view(session, setup)


@automatic.put("")
def change_automatic(
    data: AutomaticSettingsChange,
    session: DatabaseSession,
    setup: Setup,
) -> AutomaticBackupView:
    settings = auto.BackupSettings(
        enabled=data.enabled,
        folder=data.folder or None,
        interval=data.interval,
        keep=data.keep,
    )
    try:
        auto.save_settings(session, setup.vault, settings, data.passphrase)
    except auto.BackupRefused as refused:
        raise _refused(refused) from None
    session.commit()
    return _view(session, setup)


@automatic.post("/run")
async def run_automatic(request: Request, setup: Setup) -> AutomaticBackupView:
    """Write a backup now, even if nothing changed since the last one."""
    engine = request.app.state.database
    # In a thread: writing and checking a backup takes a while.
    await run_in_threadpool(auto.run, engine, setup.vault, None, force=True)
    with Session(engine) as session:
        return _view(session, setup)


def _view(session: Session, setup: auto.AutomaticBackups) -> AutomaticBackupView:
    settings = auto.load_settings(session)
    state = auto.load_state(session)
    try:
        stored = setup.vault.read() is not None
    except KeyringUnavailable:
        raise HTTPException(503, auto.Problem.KEYRING_UNAVAILABLE) from None
    return AutomaticBackupView(
        enabled=settings.enabled,
        folder=settings.folder,
        interval=settings.interval,
        keep=settings.keep,
        passphrase_stored=stored,
        last_backup_at=state.last_backup_at,
        last_backup_file=state.last_backup_file,
        current_at=state.current_at,
        last_attempt_at=state.last_attempt_at,
        last_problem=state.last_problem,
        stale=auto.is_stale(settings, state, datetime.now(UTC)),
        same_filesystem=auto.same_filesystem(settings.folder, setup.data_directory),
    )


def _refused(refused: auto.BackupRefused) -> HTTPException:
    return HTTPException(REFUSAL_STATUS.get(refused.problem, 409), refused.problem)
