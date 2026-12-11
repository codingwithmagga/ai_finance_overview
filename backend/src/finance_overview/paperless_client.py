"""Reads from a Paperless-ngx instance: addresses and requests, no database.

Only the standard library is used. `http.client` never follows redirects and
never uses a proxy from the environment, so a request goes exactly to the
configured address or nowhere.
"""

import http.client
import ipaddress
import json
import re
import ssl
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Annotated
from urllib.parse import urlencode, urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from finance_overview.config import (
    PAPERLESS_API_VERSION,
    PAPERLESS_CHOICES_PAGE_SIZE,
    PAPERLESS_MAX_CANDIDATES_PER_SEARCH,
    PAPERLESS_MAX_CHOICES,
    PAPERLESS_MAX_DOCUMENT_RESPONSE_BYTES,
    PAPERLESS_MAX_IDS_PER_REQUEST,
    PAPERLESS_MAX_NAME_LENGTH,
    PAPERLESS_MAX_RESPONSE_BYTES,
    PAPERLESS_MAX_SEARCH_RESPONSE_BYTES,
    PAPERLESS_MAX_URL_LENGTH,
    PAPERLESS_TIMEOUT_SECONDS,
)
from finance_overview.storage.models import (
    MAX_CHECKSUM_LENGTH,
    MAX_DOCUMENT_TITLE_LENGTH,
)

# A base path such as "/paperless"; no query, no fragment, nothing to escape.
PATH_PATTERN = re.compile(r"(/[A-Za-z0-9._~%-]+)*/?")
# A DNS name of letters, digits, dots, and hyphens; IP addresses are checked apart.
HOST_NAME_PATTERN = re.compile(r"[a-z0-9]([a-z0-9.-]*[a-z0-9])?")
VERSION_PATTERN = re.compile(r"[0-9A-Za-z.+-]{1,32}")
API_VERSION_PATTERN = re.compile(r"[0-9]{1,4}")
DATE_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
CHECKSUM_PATTERN = rf"^[0-9a-f]{{32,{MAX_CHECKSUM_LENGTH}}}$"
LOOPBACK_NAMES = ("localhost",)
# What a search for receipts reads: the content only to check it locally.
SEARCH_FIELDS = "id,title,created,correspondent,document_type,tags,content"


class AddressProblem(StrEnum):
    INVALID = "invalid_paperless_url"
    # Plain HTTP to another computer would send the token readable to anyone
    # on the way.
    INSECURE = "insecure_paperless_url"
    # Another computer receives the token, so the user has to say it is meant.
    NOT_CONFIRMED = "remote_not_confirmed"


class InvalidAddress(ValueError):
    def __init__(self, problem: AddressProblem) -> None:
        super().__init__(problem.value)
        self.problem = problem


class Problem(StrEnum):
    UNREACHABLE = "paperless_unreachable"
    TIMEOUT = "paperless_timeout"
    CERTIFICATE = "paperless_certificate"
    REDIRECT = "paperless_redirect"
    TOKEN_REJECTED = "paperless_token_rejected"  # noqa: S105 (a code, no token)
    FORBIDDEN = "paperless_forbidden"
    NOT_FOUND = "paperless_not_found"
    UNSUPPORTED_VERSION = "paperless_unsupported_version"
    UNEXPECTED_STATUS = "paperless_unexpected_status"
    RESPONSE_TOO_LARGE = "paperless_response_too_large"
    INVALID_RESPONSE = "paperless_invalid_response"


class PaperlessError(Exception):
    """A failed request. It names the kind of problem, never data or the token."""

    def __init__(self, problem: Problem) -> None:
        super().__init__(problem.value)
        self.problem = problem


@dataclass(frozen=True)
class Address:
    """A checked base address of a Paperless instance."""

    url: str
    https: bool
    host: str
    port: int | None
    path: str
    loopback: bool


def parse_address(text: str) -> Address:
    """Check a base address and bring it into one form, without a trailing slash."""
    if len(text) > PAPERLESS_MAX_URL_LENGTH or not text.isascii():
        raise InvalidAddress(AddressProblem.INVALID)
    try:
        parts = urlsplit(text.strip())
        port = parts.port
    except ValueError as error:
        raise InvalidAddress(AddressProblem.INVALID) from error
    host = parts.hostname
    if (
        parts.scheme not in ("http", "https")
        or not host
        or not _usable_host(host)
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
        or "?" in text
        or "#" in text
        or not PATH_PATTERN.fullmatch(parts.path)
    ):
        raise InvalidAddress(AddressProblem.INVALID)
    path = parts.path.rstrip("/")
    netloc_host = f"[{host}]" if ":" in host else host
    netloc = netloc_host if port is None else f"{netloc_host}:{port}"
    return Address(
        url=f"{parts.scheme}://{netloc}{path}",
        https=parts.scheme == "https",
        host=host,
        port=port,
        path=path,
        loopback=is_loopback(host),
    )


def _usable_host(host: str) -> bool:
    if HOST_NAME_PATTERN.fullmatch(host):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    # A zone such as %eth0 names a local interface, not a host.
    return not (isinstance(address, ipaddress.IPv6Address) and address.scope_id)


def is_loopback(host: str) -> bool:
    """Whether the name itself means this computer; names are not resolved."""
    if host.lower() in LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def require_allowed(address: Address, remote_confirmed: bool) -> None:
    """Allow this computer; another one only confirmed and over HTTPS."""
    if address.loopback:
        return
    if not address.https:
        raise InvalidAddress(AddressProblem.INSECURE)
    if not remote_confirmed:
        raise InvalidAddress(AddressProblem.NOT_CONFIRMED)


@dataclass(frozen=True)
class Overview:
    """What the connection test shows."""

    version: str | None
    document_count: int


class DocumentPage(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    count: Annotated[int, Field(ge=0)]
    results: list[object]


@dataclass(frozen=True)
class DocumentSnapshot:
    """What the app keeps of a document: never its content."""

    id: int
    title: str
    created: date | None
    original_checksum: str | None
    # Not stored with the link; it teaches which correspondent a counterparty is.
    correspondent_id: int | None = None


PaperlessId = Annotated[int, Field(strict=True, gt=0)]
Title = Annotated[str, Field(strict=True, max_length=MAX_DOCUMENT_TITLE_LENGTH)]
# Since API version 9 a plain date, without a time or a time zone.
DateText = Annotated[str, Field(strict=True, pattern=DATE_PATTERN)]


class DocumentFields(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: PaperlessId
    title: Title
    created: DateText | None
    correspondent: PaperlessId | None = None


@dataclass(frozen=True)
class FoundDocument:
    """A search result. Its content is checked, then dropped, never stored."""

    id: int
    title: str
    created: date | None
    correspondent_id: int | None
    document_type_id: int | None
    tag_ids: tuple[int, ...]
    content: str


class FoundFields(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: PaperlessId
    title: Title
    created: DateText | None
    correspondent: PaperlessId | None
    document_type: PaperlessId | None
    tags: list[PaperlessId]
    content: Annotated[str, Field(strict=True)]


class FoundPage(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    results: list[FoundFields]


class ContentFields(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: PaperlessId
    content: Annotated[str, Field(strict=True)]


class NameResource(StrEnum):
    CORRESPONDENTS = "correspondents"
    TAGS = "tags"
    DOCUMENT_TYPES = "document_types"


class Named(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    id: Annotated[int, Field(gt=0)]
    name: Annotated[str, Field(min_length=1, max_length=PAPERLESS_MAX_NAME_LENGTH)]


class NamePage(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    count: Annotated[int, Field(ge=0)]
    results: list[Named]


class DocumentMetadata(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    original_checksum: Annotated[str, Field(pattern=CHECKSUM_PATTERN)] | None


class DocumentId(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    id: Annotated[int, Field(gt=0)]


class IdPage(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    results: list[DocumentId]


def tls_context() -> ssl.SSLContext:
    """Certificates and host names are always verified."""
    return ssl.create_default_context()


def connect(address: Address) -> http.client.HTTPConnection:
    if address.https:
        return http.client.HTTPSConnection(
            address.host,
            address.port,
            timeout=PAPERLESS_TIMEOUT_SECONDS,
            context=tls_context(),
        )
    return http.client.HTTPConnection(
        address.host, address.port, timeout=PAPERLESS_TIMEOUT_SECONDS
    )


def fetch_overview(address: Address, token: str) -> Overview:
    """Ask for the version and the number of documents the token may see."""
    # One document at most: only the count is needed.
    headers, body = _get(address, token, "/api/documents/?page_size=1")
    try:
        page = DocumentPage.model_validate(_decode(body))
    except ValidationError as error:
        raise PaperlessError(Problem.INVALID_RESPONSE) from error
    version = headers.get("X-Version")
    if version is not None and not VERSION_PATTERN.fullmatch(version):
        raise PaperlessError(Problem.INVALID_RESPONSE)
    return Overview(version=version, document_count=page.count)


def fetch_document(
    address: Address, token: str, document_id: int
) -> DocumentSnapshot | None:
    """The snapshot of one document, or None if the token cannot see it."""
    try:
        _, body = _get(
            address,
            token,
            f"/api/documents/{document_id}/?fields=id,title,created,correspondent",
        )
    except PaperlessError as error:
        # The address itself was checked by the connection test.
        if error.problem is Problem.NOT_FOUND:
            return None
        raise
    _, meta = _get(address, token, f"/api/documents/{document_id}/metadata/")
    fields = _validated(DocumentFields, body)
    if fields.id != document_id:
        raise PaperlessError(Problem.INVALID_RESPONSE)
    return DocumentSnapshot(
        id=fields.id,
        title=fields.title,
        created=_date(fields.created),
        original_checksum=_validated(DocumentMetadata, meta).original_checksum,
        correspondent_id=fields.correspondent,
    )


def fetch_existing(address: Address, token: str, ids: list[int]) -> set[int]:
    """Which of these documents the token can see; deleted ones are missing."""
    wanted = sorted(set(ids))
    found: set[int] = set()
    for start in range(0, len(wanted), PAPERLESS_MAX_IDS_PER_REQUEST):
        piece = wanted[start : start + PAPERLESS_MAX_IDS_PER_REQUEST]
        listed = ",".join(map(str, piece))
        _, body = _get(
            address,
            token,
            f"/api/documents/?id__in={listed}&fields=id&page_size={len(piece)}",
        )
        returned = {d.id for d in _validated(IdPage, body).results}
        if not returned <= set(piece):
            raise PaperlessError(Problem.INVALID_RESPONSE)
        found |= returned
    return found


def search_documents(
    address: Address, token: str, filters: Mapping[str, str]
) -> list[FoundDocument]:
    """Documents that match the filters, a bounded number, with their content."""
    params = {
        **filters,
        "fields": SEARCH_FIELDS,
        "page_size": str(PAPERLESS_MAX_CANDIDATES_PER_SEARCH),
    }
    _, body = _get(
        address,
        token,
        f"/api/documents/?{urlencode(params, safe=',')}",
        PAPERLESS_MAX_SEARCH_RESPONSE_BYTES,
    )
    results = _validated(FoundPage, body).results
    if len(results) > PAPERLESS_MAX_CANDIDATES_PER_SEARCH:
        raise PaperlessError(Problem.INVALID_RESPONSE)
    return [
        FoundDocument(
            id=found.id,
            title=found.title,
            created=_date(found.created),
            correspondent_id=found.correspondent,
            document_type_id=found.document_type,
            tag_ids=tuple(found.tags),
            content=found.content,
        )
        for found in results
    ]


def fetch_content(address: Address, token: str, document_id: int) -> str | None:
    """The text of one document, or None if the token cannot see it.

    The caller reads it in memory only and never stores or logs it.
    """
    try:
        _, body = _get(
            address,
            token,
            f"/api/documents/{document_id}/?fields=id,content",
            PAPERLESS_MAX_DOCUMENT_RESPONSE_BYTES,
        )
    except PaperlessError as error:
        if error.problem is Problem.NOT_FOUND:
            return None
        raise
    fields = _validated(ContentFields, body)
    if fields.id != document_id:
        raise PaperlessError(Problem.INVALID_RESPONSE)
    return fields.content


def find_correspondents(address: Address, token: str, word: str) -> dict[int, str]:
    """Correspondents whose name contains the word; a bounded number."""
    params = {
        "name__icontains": word,
        "fields": "id,name",
        "page_size": str(PAPERLESS_MAX_CANDIDATES_PER_SEARCH),
    }
    _, body = _get(
        address, token, f"/api/correspondents/?{urlencode(params, safe=',')}"
    )
    page = _validated(NamePage, body)
    if len(page.results) > PAPERLESS_MAX_CANDIDATES_PER_SEARCH:
        raise PaperlessError(Problem.INVALID_RESPONSE)
    return {named.id: named.name for named in page.results}


def fetch_names(
    address: Address, token: str, resource: NameResource, ids: set[int]
) -> dict[int, str]:
    """The names of these correspondents, tags, or document types."""
    wanted = sorted(ids)
    names: dict[int, str] = {}
    for start in range(0, len(wanted), PAPERLESS_MAX_IDS_PER_REQUEST):
        piece = wanted[start : start + PAPERLESS_MAX_IDS_PER_REQUEST]
        listed = ",".join(map(str, piece))
        _, body = _get(
            address,
            token,
            f"/api/{resource}/?id__in={listed}&fields=id,name&page_size={len(piece)}",
        )
        page = _validated(NamePage, body)
        returned = {named.id: named.name for named in page.results}
        if not returned.keys() <= set(piece):
            raise PaperlessError(Problem.INVALID_RESPONSE)
        names |= returned
    return names


def fetch_all_names(
    address: Address, token: str, resource: NameResource
) -> dict[int, str]:
    """All tags or document types the token may see, page by page."""
    names: dict[int, str] = {}
    page_number = 1
    while True:
        _, body = _get(
            address,
            token,
            f"/api/{resource}/?fields=id,name&ordering=name"
            f"&page_size={PAPERLESS_CHOICES_PAGE_SIZE}&page={page_number}",
        )
        page = _validated(NamePage, body)
        if page.count > PAPERLESS_MAX_CHOICES:
            raise PaperlessError(Problem.RESPONSE_TOO_LARGE)
        names |= {named.id: named.name for named in page.results}
        if not page.results or len(names) >= page.count:
            return names
        page_number += 1
        # An instance that keeps answering with new pages is no Paperless.
        if page_number * PAPERLESS_CHOICES_PAGE_SIZE > PAPERLESS_MAX_CHOICES * 2:
            raise PaperlessError(Problem.INVALID_RESPONSE)


def _date(text: str | None) -> date | None:
    if text is None:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as error:
        raise PaperlessError(Problem.INVALID_RESPONSE) from error


def _validated[M: BaseModel](model: type[M], body: bytes) -> M:
    try:
        return model.model_validate(_decode(body))
    except ValidationError as error:
        raise PaperlessError(Problem.INVALID_RESPONSE) from error


def _get(
    address: Address,
    token: str,
    path: str,
    limit: int = PAPERLESS_MAX_RESPONSE_BYTES,
) -> tuple[http.client.HTTPMessage, bytes]:
    connection = connect(address)
    try:
        connection.request(
            "GET",
            address.path + path,
            headers={
                "Accept": f"application/json; version={PAPERLESS_API_VERSION}",
                "Authorization": f"Token {token}",
                "User-Agent": "finance-overview",
            },
        )
        response = connection.getresponse()
        _check_status(response)
        _check_api_version(response.headers)
        _check_type(response.headers)
        return response.headers, _read_bounded(response, limit)
    except ssl.SSLCertVerificationError as error:
        raise PaperlessError(Problem.CERTIFICATE) from error
    except TimeoutError as error:
        raise PaperlessError(Problem.TIMEOUT) from error
    except http.client.HTTPException as error:
        raise PaperlessError(Problem.INVALID_RESPONSE) from error
    except OSError as error:
        raise PaperlessError(Problem.UNREACHABLE) from error
    finally:
        connection.close()


STATUS_PROBLEMS = {
    401: Problem.TOKEN_REJECTED,
    403: Problem.FORBIDDEN,
    404: Problem.NOT_FOUND,
    # Paperless answers so when it does not know the version in Accept.
    406: Problem.UNSUPPORTED_VERSION,
}


def _check_status(response: http.client.HTTPResponse) -> None:
    if response.status == 200:
        return
    if 300 <= response.status < 400:
        raise PaperlessError(Problem.REDIRECT)
    problem = STATUS_PROBLEMS.get(response.status, Problem.UNEXPECTED_STATUS)
    raise PaperlessError(problem)


def _check_api_version(headers: http.client.HTTPMessage) -> None:
    """The newest API version of the instance, if it says, must not be too old."""
    newest = headers.get("X-Api-Version")
    if newest is None:
        return
    if not API_VERSION_PATTERN.fullmatch(newest):
        raise PaperlessError(Problem.INVALID_RESPONSE)
    if int(newest) < PAPERLESS_API_VERSION:
        raise PaperlessError(Problem.UNSUPPORTED_VERSION)


def _check_type(headers: http.client.HTTPMessage) -> None:
    if headers.get_content_type() != "application/json":
        raise PaperlessError(Problem.INVALID_RESPONSE)


def _read_bounded(response: http.client.HTTPResponse, limit: int) -> bytes:
    length = response.headers.get("Content-Length")
    if length is not None and length.isdigit() and (int(length) > limit):
        raise PaperlessError(Problem.RESPONSE_TOO_LARGE)
    body = response.read(limit + 1)
    if len(body) > limit:
        raise PaperlessError(Problem.RESPONSE_TOO_LARGE)
    return body


def _decode(body: bytes) -> object:
    try:
        return json.loads(body)
    # Deeply nested arrays exhaust the recursion limit of the parser.
    except (ValueError, RecursionError) as error:
        raise PaperlessError(Problem.INVALID_RESPONSE) from error
