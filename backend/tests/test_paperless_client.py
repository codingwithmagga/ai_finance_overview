import json
import ssl
from collections.abc import Iterator
from datetime import date

import pytest
from fake_paperless import (
    TOKEN,
    Answer,
    FakePaperless,
    document,
    document_page,
    id_page,
    metadata,
    running,
)

from finance_overview import paperless_client
from finance_overview.config import PAPERLESS_MAX_RESPONSE_BYTES
from finance_overview.paperless_client import (
    AddressProblem,
    DocumentSnapshot,
    InvalidAddress,
    PaperlessError,
    Problem,
    fetch_document,
    fetch_existing,
    fetch_overview,
    parse_address,
    require_allowed,
)


@pytest.fixture
def paperless() -> Iterator[FakePaperless]:
    with running() as fake:
        yield fake


def overview(fake: FakePaperless, token: str = TOKEN) -> paperless_client.Overview:
    return fetch_overview(parse_address(fake.url), token)


def problem_of(fake: FakePaperless, token: str = TOKEN) -> Problem:
    with pytest.raises(PaperlessError) as caught:
        overview(fake, token)
    return caught.value.problem


@pytest.mark.parametrize(
    ("text", "url", "loopback"),
    [
        ("http://localhost:8010", "http://localhost:8010", True),
        ("http://LOCALHOST:8010/", "http://localhost:8010", True),
        ("http://127.0.0.1:8010/paperless/", "http://127.0.0.1:8010/paperless", True),
        ("http://127.5.6.7", "http://127.5.6.7", True),
        ("http://[::1]:8010", "http://[::1]:8010", True),
        ("https://paperless.invalid", "https://paperless.invalid", False),
        ("https://192.0.2.10:8443/docs", "https://192.0.2.10:8443/docs", False),
        # A name is not resolved: only the name localhost counts.
        ("https://localhost.invalid", "https://localhost.invalid", False),
        ("https://[2001:db8::1]", "https://[2001:db8::1]", False),
    ],
)
def test_addresses_are_brought_into_one_form(
    text: str, url: str, loopback: bool
) -> None:
    address = parse_address(text)

    assert address.url == url
    assert address.loopback is loopback


@pytest.mark.parametrize(
    "text",
    [
        "",
        "localhost:8010",
        "ftp://localhost",
        "file:///etc/passwd",
        "http://",
        "http://user:secret@localhost",
        "http://localhost?next=1",
        "http://localhost/#top",
        "http://localhost:99999",
        "http://localhost/a b",
        "http://exa mple.invalid",
        "http://exa_mple.invalid",
        "http://%6cocalhost",
        "http://[fe80::1%25eth0]",
        "http://localhost/ä",
        "http://localhost\r\nX-Injected: 1",
        "http://" + "a" * 600,
    ],
)
def test_invalid_addresses_are_refused(text: str) -> None:
    with pytest.raises(InvalidAddress) as caught:
        parse_address(text)

    assert caught.value.problem is AddressProblem.INVALID


def test_this_computer_is_allowed_without_confirmation() -> None:
    require_allowed(parse_address("http://localhost:8010"), remote_confirmed=False)


def test_another_computer_needs_a_confirmation() -> None:
    address = parse_address("https://paperless.invalid")

    with pytest.raises(InvalidAddress) as caught:
        require_allowed(address, remote_confirmed=False)

    assert caught.value.problem is AddressProblem.NOT_CONFIRMED
    require_allowed(address, remote_confirmed=True)


def test_plain_http_to_another_computer_is_refused_even_confirmed() -> None:
    with pytest.raises(InvalidAddress) as caught:
        require_allowed(parse_address("http://192.0.2.10"), remote_confirmed=True)

    assert caught.value.problem is AddressProblem.INSECURE


def test_certificates_and_host_names_are_verified() -> None:
    context = paperless_client.tls_context()

    assert context.verify_mode is ssl.CERT_REQUIRED
    assert context.check_hostname is True


def test_reads_the_version_and_the_visible_documents(
    paperless: FakePaperless,
) -> None:
    paperless.answer.body = document_page(count=42)

    result = overview(paperless)

    assert result == paperless_client.Overview(version="2.99.0", document_count=42)
    [seen] = paperless.requests
    assert seen.path == "/api/documents/?page_size=1"
    assert seen.headers["Accept"] == "application/json; version=10"
    assert seen.headers["Authorization"] == f"Token {TOKEN}"


def test_a_base_path_is_kept(paperless: FakePaperless) -> None:
    fetch_overview(parse_address(paperless.url + "/paperless/"), TOKEN)

    assert paperless.requests[0].path == "/paperless/api/documents/?page_size=1"


def test_a_missing_version_header_is_no_error(paperless: FakePaperless) -> None:
    del paperless.answer.headers["X-Version"]

    assert overview(paperless).version is None


def test_a_rejected_token_is_reported(paperless: FakePaperless) -> None:
    wrong = "invented-wrong-token"

    assert problem_of(paperless, wrong) is Problem.TOKEN_REJECTED


@pytest.mark.parametrize(
    ("status", "problem"),
    [
        (403, Problem.FORBIDDEN),
        (404, Problem.NOT_FOUND),
        (406, Problem.UNSUPPORTED_VERSION),
        (500, Problem.UNEXPECTED_STATUS),
        (301, Problem.REDIRECT),
        (302, Problem.REDIRECT),
        (308, Problem.REDIRECT),
    ],
)
def test_statuses_are_reported(
    paperless: FakePaperless, status: int, problem: Problem
) -> None:
    paperless.answer.status = status
    paperless.answer.headers["Location"] = "http://192.0.2.10/elsewhere"

    assert problem_of(paperless) is problem
    # A redirect is never followed.
    assert len(paperless.requests) == 1


def test_an_older_api_version_is_reported(paperless: FakePaperless) -> None:
    paperless.answer.headers["X-Api-Version"] = "9"

    assert problem_of(paperless) is Problem.UNSUPPORTED_VERSION


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("X-Api-Version", "ten"),
        ("X-Version", "<script>"),
        ("Content-Type", "text/html"),
    ],
)
def test_malformed_headers_are_reported(
    paperless: FakePaperless, name: str, value: str
) -> None:
    paperless.answer.headers[name] = value

    assert problem_of(paperless) is Problem.INVALID_RESPONSE


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"not json",
        b"[]",
        b'{"count": -1, "results": []}',
        b'{"count": "3", "results": []}',
        b'{"count": 3.5, "results": []}',
        b'{"count": true, "results": []}',
        b'{"results": []}',
        b'{"count": 3}',
        b'{"count": 3, "results": {}}',
        b"[" * 100_000,
    ],
)
def test_malformed_bodies_are_reported(paperless: FakePaperless, body: bytes) -> None:
    paperless.answer.body = body

    assert problem_of(paperless) is Problem.INVALID_RESPONSE


def test_an_oversized_body_is_refused(paperless: FakePaperless) -> None:
    paperless.answer.body = json.dumps(
        {"count": 1, "results": ["x" * PAPERLESS_MAX_RESPONSE_BYTES]}
    ).encode()

    assert problem_of(paperless) is Problem.RESPONSE_TOO_LARGE


def test_an_oversized_body_without_length_is_refused(
    paperless: FakePaperless,
) -> None:
    paperless.answer.body = b" " * (PAPERLESS_MAX_RESPONSE_BYTES + 10)
    # A wrong, small length must not let more through either.
    paperless.answer.headers["Content-Length"] = "chunked-ish"

    assert problem_of(paperless) is Problem.RESPONSE_TOO_LARGE


def test_a_slow_instance_times_out(
    paperless: FakePaperless, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(paperless_client, "PAPERLESS_TIMEOUT_SECONDS", 0.2)
    paperless.answer.delay = 1

    assert problem_of(paperless) is Problem.TIMEOUT


def test_an_unreachable_instance_is_reported() -> None:
    with running() as fake:
        url = fake.url
    # The port is closed now.
    with pytest.raises(PaperlessError) as caught:
        fetch_overview(parse_address(url), TOKEN)

    assert caught.value.problem is Problem.UNREACHABLE


def test_errors_never_quote_the_token(paperless: FakePaperless) -> None:
    paperless.answer.status = 500

    with pytest.raises(PaperlessError) as caught:
        overview(paperless)

    assert TOKEN not in str(caught.value)
    assert TOKEN not in repr(caught.value)


def serve_document(
    fake: FakePaperless, body: bytes | None = None, meta: bytes | None = None
) -> None:
    fake.routes["/api/documents/7/"] = Answer(body=body or document())
    fake.routes["/api/documents/7/metadata/"] = Answer(body=meta or metadata())


def test_reads_the_snapshot_of_a_document(paperless: FakePaperless) -> None:
    serve_document(paperless)

    snapshot = fetch_document(parse_address(paperless.url), TOKEN, 7)

    assert snapshot == DocumentSnapshot(
        id=7,
        title="Invented receipt",
        created=date(2026, 3, 2),
        original_checksum="0123456789abcdef0123456789abcdef",
    )
    first = paperless.requests[0].path
    assert first.startswith("/api/documents/7/?")
    # Never the content: it holds amounts and names.
    assert "fields=id,title,created" in first
    assert paperless.requests[1].path == "/api/documents/7/metadata/"


def test_a_document_without_date_or_checksum_is_read(
    paperless: FakePaperless,
) -> None:
    serve_document(paperless, document(created=None), metadata(checksum=None))

    snapshot = fetch_document(parse_address(paperless.url), TOKEN, 7)

    assert snapshot is not None
    assert (snapshot.created, snapshot.original_checksum) == (None, None)


def test_a_document_that_paperless_does_not_know_is_none(
    paperless: FakePaperless,
) -> None:
    paperless.answer = Answer(status=404, body=b'{"detail": "Not found."}')

    assert fetch_document(parse_address(paperless.url), TOKEN, 7) is None


@pytest.mark.parametrize(
    ("body", "meta"),
    [
        (document(id_=8), None),
        (document(title="x" * 201), None),
        (document(created="02.03.2026"), None),
        (document(created="2026-02-30"), None),
        (document(created="2026-03-02T10:00:00+01:00"), None),
        (json.dumps({"id": 7, "title": "x", "created": 1772409600}).encode(), None),
        (json.dumps({"id": 7, "title": 5, "created": None}).encode(), None),
        (None, metadata(checksum="not-hex")),
        (None, b"[]"),
    ],
)
def test_a_malformed_document_is_reported(
    paperless: FakePaperless, body: bytes | None, meta: bytes | None
) -> None:
    serve_document(paperless, body, meta)

    with pytest.raises(PaperlessError) as caught:
        fetch_document(parse_address(paperless.url), TOKEN, 7)

    assert caught.value.problem is Problem.INVALID_RESPONSE


def test_reads_which_documents_exist(paperless: FakePaperless) -> None:
    paperless.answer = Answer(body=id_page(3, 9))

    found = fetch_existing(parse_address(paperless.url), TOKEN, [9, 3, 4])

    assert found == {3, 9}
    path = paperless.requests[0].path
    assert "id__in=3,4,9" in path
    assert "fields=id" in path
    assert "page_size=3" in path


def test_existing_documents_are_asked_for_in_bounded_pieces(
    paperless: FakePaperless, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(paperless_client, "PAPERLESS_MAX_IDS_PER_REQUEST", 2)
    paperless.answer = Answer(body=id_page())

    assert fetch_existing(parse_address(paperless.url), TOKEN, [1, 2, 3]) == set()

    assert len(paperless.requests) == 2


def test_no_ids_need_no_request(paperless: FakePaperless) -> None:
    assert fetch_existing(parse_address(paperless.url), TOKEN, []) == set()
    assert paperless.requests == []


def test_an_answer_with_documents_not_asked_for_is_reported(
    paperless: FakePaperless,
) -> None:
    paperless.answer = Answer(body=id_page(3, 5))

    with pytest.raises(PaperlessError) as caught:
        fetch_existing(parse_address(paperless.url), TOKEN, [3])

    assert caught.value.problem is Problem.INVALID_RESPONSE
