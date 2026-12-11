"""Paperless API: the optional, read-only connection to a Paperless-ngx instance.

The base address lives in the database, the token only in the keyring. No
request goes to Paperless unless the connection is enabled, and the token never
leaves the backend except towards that instance.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from sqlalchemy.orm import Session

from finance_overview import paperless_client
from finance_overview.accounts import DatabaseSession
from finance_overview.config import (
    PAPERLESS_DEFAULT_WINDOW_DAYS,
    PAPERLESS_DEFAULT_YEARLY_WINDOW_DAYS,
    PAPERLESS_MAX_EXCLUDED,
    PAPERLESS_MAX_TOKEN_LENGTH,
    PAPERLESS_MAX_URL_LENGTH,
    PAPERLESS_MAX_WINDOW_DAYS,
)
from finance_overview.paperless_client import (
    Address,
    AddressProblem,
    InvalidAddress,
    NameResource,
    PaperlessError,
)
from finance_overview.storage import keys
from finance_overview.storage.errors import KeyringUnavailable
from finance_overview.storage.models import Setting

ENABLED_KEY = "paperless_enabled"
BASE_URL_KEY = "paperless_base_url"
SUGGESTIONS_KEY = "paperless_suggestions"
CONTRACT_DOCUMENTS_KEY = "paperless_contract_documents"
# Paperless numbers its objects with 32-bit integers.
MAX_PAPERLESS_ID = 2**31 - 1


class Refusal(StrEnum):
    URL_REQUIRED = "paperless_url_required"
    DISABLED = "paperless_disabled"
    TOKEN_MISSING = "paperless_token_missing"  # noqa: S105 (a code, no token)
    KEYRING_UNAVAILABLE = "keyring_unavailable"


@dataclass(frozen=True)
class TokenVault:
    """The token entry of this data set in the keyring."""

    store: keys.TokenStore
    service: str

    def read(self) -> str | None:
        return self._guarded(lambda: self.store.read_token(self.service))

    def write(self, token: str) -> None:
        self._guarded(lambda: self.store.write_token(self.service, token))

    def delete(self) -> None:
        self._guarded(lambda: self.store.delete_token(self.service))

    @staticmethod
    def _guarded[T](action: Callable[[], T]) -> T:
        try:
            return action()
        except KeyringUnavailable as error:
            raise HTTPException(503, Refusal.KEYRING_UNAVAILABLE) from error


def token_vault(request: Request) -> TokenVault:
    return request.app.state.tokens


Tokens = Annotated[TokenVault, Depends(token_vault)]

# Paperless tokens are hexadecimal; anything visible without spaces is taken,
# but nothing that could break the request header.
Token = Annotated[
    str,
    StringConstraints(
        min_length=1, max_length=PAPERLESS_MAX_TOKEN_LENGTH, pattern=r"^[!-~]+$"
    ),
]


class PaperlessSettings(BaseModel):
    enabled: bool
    base_url: str | None
    # Whether the address is another computer; it was confirmed when saved.
    remote: bool
    token_stored: bool


class SettingsChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    base_url: (
        Annotated[str, StringConstraints(max_length=PAPERLESS_MAX_URL_LENGTH)] | None
    )
    confirm_remote: bool = False
    # Absent keeps the stored token. It is never sent back.
    token: Token | None = None


class ConnectionTest(BaseModel):
    version: str | None
    document_count: int


PaperlessId = Annotated[int, Field(strict=True, ge=1, le=MAX_PAPERLESS_ID)]
WindowDays = Annotated[int, Field(strict=True, ge=1, le=PAPERLESS_MAX_WINDOW_DAYS)]
PaperlessIds = Annotated[list[PaperlessId], Field(max_length=PAPERLESS_MAX_EXCLUDED)]


class SuggestionSettings(BaseModel):
    """What receipt suggestions leave out, and how far they look."""

    model_config = ConfigDict(extra="forbid")

    # Such as bank statements: they list every amount and would always win.
    excluded_tags: PaperlessIds = []
    excluded_document_types: PaperlessIds = []
    window_days: WindowDays = PAPERLESS_DEFAULT_WINDOW_DAYS
    # For payments of a yearly series, whose invoices often come early.
    yearly_window_days: WindowDays = PAPERLESS_DEFAULT_YEARLY_WINDOW_DAYS


class ContractDocumentSettings(BaseModel):
    """Tags and document types that mark contract documents; none means any."""

    model_config = ConfigDict(extra="forbid")

    tags: PaperlessIds = []
    document_types: PaperlessIds = []


class Choice(BaseModel):
    id: int
    name: str


class Choices(BaseModel):
    """Tags and document types of Paperless to exclude; never stored."""

    tags: list[Choice]
    document_types: list[Choice]


router = APIRouter(prefix="/paperless")


@router.get("")
def read_settings(session: DatabaseSession, tokens: Tokens) -> PaperlessSettings:
    return _view(session, tokens)


@router.put("")
def change_settings(
    data: SettingsChange, session: DatabaseSession, tokens: Tokens
) -> PaperlessSettings:
    address = _checked_address(data)
    stored_url = _stored_url(session)
    new_url = address.url if address else None
    if data.token is not None:
        tokens.write(data.token)
    elif new_url != stored_url:
        # A token meant for one instance must never reach another one.
        tokens.delete()
    _store(session, ENABLED_KEY, "true" if data.enabled else "false")
    _store(session, BASE_URL_KEY, new_url)
    session.commit()
    return _view(session, tokens)


@router.delete("/token", status_code=204)
def delete_token(tokens: Tokens) -> Response:
    tokens.delete()
    return Response(status_code=204)


@router.post("/test")
def test_connection(session: DatabaseSession, tokens: Tokens) -> ConnectionTest:
    """Ask the instance for its version and the number of visible documents."""
    connection = open_connection(session, tokens)
    try:
        overview = paperless_client.fetch_overview(connection.address, connection.token)
    except PaperlessError as error:
        raise HTTPException(502, error.problem.value) from error
    return ConnectionTest(
        version=overview.version, document_count=overview.document_count
    )


@router.get("/suggestion-settings")
def read_suggestion_settings(session: DatabaseSession) -> SuggestionSettings:
    return suggestion_settings(session)


@router.put("/suggestion-settings")
def change_suggestion_settings(
    data: SuggestionSettings, session: DatabaseSession
) -> SuggestionSettings:
    cleaned = data.model_copy(
        update={
            "excluded_tags": sorted(set(data.excluded_tags)),
            "excluded_document_types": sorted(set(data.excluded_document_types)),
        }
    )
    _store(session, SUGGESTIONS_KEY, cleaned.model_dump_json())
    session.commit()
    return cleaned


@router.get("/contract-document-settings")
def read_contract_document_settings(
    session: DatabaseSession,
) -> ContractDocumentSettings:
    return contract_document_settings(session)


@router.put("/contract-document-settings")
def change_contract_document_settings(
    data: ContractDocumentSettings, session: DatabaseSession
) -> ContractDocumentSettings:
    cleaned = ContractDocumentSettings(
        tags=sorted(set(data.tags)), document_types=sorted(set(data.document_types))
    )
    _store(session, CONTRACT_DOCUMENTS_KEY, cleaned.model_dump_json())
    session.commit()
    return cleaned


@router.get("/choices")
def read_choices(session: DatabaseSession, tokens: Tokens) -> Choices:
    """The tags and document types the user can exclude from suggestions."""
    connection = open_connection(session, tokens)
    try:
        tags = paperless_client.fetch_all_names(
            connection.address, connection.token, NameResource.TAGS
        )
        types = paperless_client.fetch_all_names(
            connection.address, connection.token, NameResource.DOCUMENT_TYPES
        )
    except PaperlessError as error:
        raise HTTPException(502, error.problem.value) from error
    return Choices(tags=_choices(tags), document_types=_choices(types))


def suggestion_settings(session: Session) -> SuggestionSettings:
    setting = session.get(Setting, SUGGESTIONS_KEY)
    if setting is None:
        return SuggestionSettings()
    try:
        return SuggestionSettings.model_validate_json(setting.value)
    except ValidationError as error:
        # Written only by this module; anything else is a broken database.
        raise RuntimeError("stored suggestion settings are invalid") from error


def contract_document_settings(session: Session) -> ContractDocumentSettings:
    setting = session.get(Setting, CONTRACT_DOCUMENTS_KEY)
    if setting is None:
        return ContractDocumentSettings()
    try:
        return ContractDocumentSettings.model_validate_json(setting.value)
    except ValidationError as error:
        # Written only by this module; anything else is a broken database.
        raise RuntimeError("stored contract document settings are invalid") from error


def _choices(names: dict[int, str]) -> list[Choice]:
    return [
        Choice(id=id_, name=name)
        for id_, name in sorted(names.items(), key=lambda item: (item[1], item[0]))
    ]


@dataclass(frozen=True)
class Connection:
    address: Address
    token: str


def open_connection(session: Session, tokens: TokenVault) -> Connection:
    """The address and token to use, or a refusal; no request is sent here."""
    if not _enabled(session):
        raise HTTPException(409, Refusal.DISABLED)
    stored_url = _stored_url(session)
    if stored_url is None:
        raise HTTPException(409, Refusal.URL_REQUIRED)
    token = tokens.read()
    if token is None:
        raise HTTPException(409, Refusal.TOKEN_MISSING)
    # Stored only after the checks and the confirmation of a remote address.
    return Connection(paperless_client.parse_address(stored_url), token)


def document_url(session: Session, document_id: int) -> str | None:
    """Where the browser opens a document; it follows a moved instance."""
    stored_url = _stored_url(session)
    return (
        None if stored_url is None else f"{stored_url}/documents/{document_id}/details"
    )


def _checked_address(data: SettingsChange) -> Address | None:
    if data.base_url is None or not data.base_url.strip():
        if data.enabled:
            raise HTTPException(422, Refusal.URL_REQUIRED)
        return None
    try:
        address = paperless_client.parse_address(data.base_url)
        paperless_client.require_allowed(address, data.confirm_remote)
    except InvalidAddress as error:
        status = 409 if error.problem is AddressProblem.NOT_CONFIRMED else 422
        raise HTTPException(status, error.problem.value) from error
    return address


def _view(session: Session, tokens: TokenVault) -> PaperlessSettings:
    url = _stored_url(session)
    return PaperlessSettings(
        enabled=_enabled(session),
        base_url=url,
        remote=url is not None and not paperless_client.parse_address(url).loopback,
        token_stored=tokens.read() is not None,
    )


def _enabled(session: Session) -> bool:
    setting = session.get(Setting, ENABLED_KEY)
    return setting is not None and setting.value == "true"


def _stored_url(session: Session) -> str | None:
    setting = session.get(Setting, BASE_URL_KEY)
    return None if setting is None else setting.value


def _store(session: Session, key: str, value: str | None) -> None:
    setting = session.get(Setting, key)
    if value is None:
        if setting is not None:
            session.delete(setting)
    elif setting is None:
        session.add(Setting(key=key, value=value))
    else:
        setting.value = value
