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
    found,
    found_page,
    id_page,
    metadata,
    name_page,
    running,
)

from finance_overview import paperless_client
from finance_overview.config import (
    PAPERLESS_MAX_CANDIDATES_PER_SEARCH,
    PAPERLESS_MAX_RESPONSE_BYTES,
)
from finance_overview.paperless_client import (
    AddressProblem,
    DocumentSnapshot,
    FoundDocument,
    InvalidAddress,
    NameResource,
    PaperlessError,
    Problem,
    fetch_all_names,
    fetch_document,
    fetch_existing,
    fetch_names,
    fetch_overview,
    parse_address,
    require_allowed,
    search_documents,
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


def test_the_snapshot_names_the_correspondent(paperless: FakePaperless) -> None:
    serve_document(paperless, document(correspondent=3))

    snapshot = fetch_document(parse_address(paperless.url), TOKEN, 7)

    assert snapshot is not None
    assert snapshot.correspondent_id == 3


def test_searches_documents_with_bounded_results(paperless: FakePaperless) -> None:
    paperless.answer = Answer(body=found_page(found(tags=(4,), document_type=2)))

    results = search_documents(
        parse_address(paperless.url),
        TOKEN,
        {"content__icontains": "49,99", "tags__id__none": "4,5"},
    )

    assert results == [
        FoundDocument(
            id=7,
            title="Invented receipt",
            created=date(2026, 3, 8),
            correspondent_id=3,
            document_type_id=2,
            tag_ids=(4,),
            content="Erfundener Laden\nSumme 49,99 EUR",
        )
    ]
    path = paperless.requests[0].path
    assert path.startswith("/api/documents/?")
    assert "content__icontains=49,99" in path
    assert "tags__id__none=4,5" in path
    assert f"page_size={PAPERLESS_MAX_CANDIDATES_PER_SEARCH}" in path
    assert "fields=id,title,created,correspondent,document_type,tags,content" in path


def test_a_quoted_phrase_is_sent_escaped(paperless: FakePaperless) -> None:
    paperless.answer = Answer(body=found_page())

    search_documents(parse_address(paperless.url), TOKEN, {"query": '"49,99"'})

    assert "query=%2249,99%22" in paperless.requests[0].path


def test_a_search_answer_may_be_larger_than_others(paperless: FakePaperless) -> None:
    long_text = "x" * PAPERLESS_MAX_RESPONSE_BYTES
    paperless.answer = Answer(body=found_page(found(content=long_text)))

    results = search_documents(parse_address(paperless.url), TOKEN, {})

    assert len(results[0].content) == PAPERLESS_MAX_RESPONSE_BYTES


@pytest.mark.parametrize(
    "result",
    [
        found(id_=0),
        found(tags=("4",)),  # type: ignore[arg-type]
        found(content=None),  # type: ignore[arg-type]
        found(created="08.03.2026"),
        found(correspondent=-1),
        {"id": 7, "title": "Invented receipt"},
    ],
)
def test_malformed_search_results_are_reported(
    paperless: FakePaperless, result: dict[str, object]
) -> None:
    paperless.answer = Answer(body=found_page(result))

    with pytest.raises(PaperlessError) as caught:
        search_documents(parse_address(paperless.url), TOKEN, {})

    assert caught.value.problem is Problem.INVALID_RESPONSE


def test_more_search_results_than_asked_for_are_reported(
    paperless: FakePaperless,
) -> None:
    many = [found(id_=n) for n in range(1, PAPERLESS_MAX_CANDIDATES_PER_SEARCH + 2)]
    paperless.answer = Answer(body=found_page(*many))

    with pytest.raises(PaperlessError) as caught:
        search_documents(parse_address(paperless.url), TOKEN, {})

    assert caught.value.problem is Problem.INVALID_RESPONSE


def test_reads_names_of_correspondents(paperless: FakePaperless) -> None:
    paperless.answer = Answer(body=name_page((3, "Erfundener Laden")))

    names = fetch_names(
        parse_address(paperless.url), TOKEN, NameResource.CORRESPONDENTS, {3, 4}
    )

    assert names == {3: "Erfundener Laden"}
    path = paperless.requests[0].path
    assert path.startswith("/api/correspondents/?id__in=3,4&fields=id,name")


def test_names_not_asked_for_are_reported(paperless: FakePaperless) -> None:
    paperless.answer = Answer(body=name_page((5, "Anderer Laden")))

    with pytest.raises(PaperlessError) as caught:
        fetch_names(parse_address(paperless.url), TOKEN, NameResource.TAGS, {3})

    assert caught.value.problem is Problem.INVALID_RESPONSE


@pytest.mark.parametrize(
    "body",
    [
        name_page((3, "")),
        name_page((3, "x" * 257)),
        b'{"count": 1, "results": [{"id": "3", "name": "x"}]}',
    ],
)
def test_malformed_names_are_reported(paperless: FakePaperless, body: bytes) -> None:
    paperless.answer = Answer(body=body)

    with pytest.raises(PaperlessError) as caught:
        fetch_names(parse_address(paperless.url), TOKEN, NameResource.TAGS, {3})

    assert caught.value.problem is Problem.INVALID_RESPONSE


def test_reads_all_tags_page_by_page(
    paperless: FakePaperless, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(paperless_client, "PAPERLESS_CHOICES_PAGE_SIZE", 2)
    paperless.matching = [
        ("page=1", Answer(body=name_page((1, "Auszug"), (2, "Rechnung"), count=3))),
        ("page=2", Answer(body=name_page((3, "Vertrag"), count=3))),
    ]

    names = fetch_all_names(parse_address(paperless.url), TOKEN, NameResource.TAGS)

    assert names == {1: "Auszug", 2: "Rechnung", 3: "Vertrag"}
    assert [r.path.split("?")[0] for r in paperless.requests] == ["/api/tags/"] * 2


def test_too_many_choices_are_refused(paperless: FakePaperless) -> None:
    paperless.answer = Answer(body=name_page((1, "Kontoauszug"), count=100_000))

    with pytest.raises(PaperlessError) as caught:
        fetch_all_names(
            parse_address(paperless.url), TOKEN, NameResource.DOCUMENT_TYPES
        )

    assert caught.value.problem is Problem.RESPONSE_TOO_LARGE


def test_endless_pages_are_reported(
    paperless: FakePaperless, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(paperless_client, "PAPERLESS_CHOICES_PAGE_SIZE", 1)
    # The same document type again and again never reaches the count.
    paperless.answer = Answer(body=name_page((1, "Kontoauszug"), count=2))

    with pytest.raises(PaperlessError) as caught:
        fetch_all_names(parse_address(paperless.url), TOKEN, NameResource.TAGS)

    assert caught.value.problem is Problem.INVALID_RESPONSE
