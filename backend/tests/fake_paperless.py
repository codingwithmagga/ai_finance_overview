"""A stand-in for a Paperless-ngx instance on the loopback interface.

It serves invented answers only, records what it was asked, and lets tests
choose the status, headers, body, and a delay.
"""

import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = "0123456789abcdef0123456789abcdef01234567"  # noqa: S105 (invented)


def document(
    id_: int = 7,
    title: str = "Invented receipt",
    created: str | None = "2026-03-02",
) -> bytes:
    return json.dumps({"id": id_, "title": title, "created": created}).encode()


def metadata(checksum: str | None = "0123456789abcdef0123456789abcdef") -> bytes:
    return json.dumps(
        {"original_checksum": checksum, "original_size": 1234, "original_metadata": []}
    ).encode()


def id_page(*ids: int) -> bytes:
    return json.dumps(
        {
            "count": len(ids),
            "next": None,
            "previous": None,
            "results": [{"id": id_} for id_ in ids],
        }
    ).encode()


def document_page(count: int = 3) -> bytes:
    return json.dumps(
        {
            "count": count,
            "next": None,
            "previous": None,
            "all": list(range(1, count + 1)),
            "results": [{"id": 1, "title": "Invented receipt"}] if count else [],
        }
    ).encode()


@dataclass
class Answer:
    status: int = 200
    headers: dict[str, str] = field(
        default_factory=lambda: {
            "Content-Type": "application/json",
            "X-Api-Version": "10",
            "X-Version": "2.99.0",
        }
    )
    body: bytes = field(default_factory=document_page)
    delay: float = 0
    # Checks the token like Paperless does; None leaves the status alone.
    token: str | None = TOKEN


@dataclass
class Seen:
    method: str
    path: str
    headers: dict[str, str]


class FakePaperless:
    def __init__(self) -> None:
        self.answer = Answer()
        # Answers for a path without its query; others get `answer`.
        self.routes: dict[str, Answer] = {}
        self.requests: list[Seen] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 (name given by the base class)
                fake.requests.append(
                    Seen("GET", self.path, {k: v for k, v in self.headers.items()})
                )
                answer = fake.routes.get(self.path.split("?")[0], fake.answer)
                time.sleep(answer.delay)
                status = answer.status
                if answer.token and self.headers.get("Authorization") != (
                    f"Token {answer.token}"
                ):
                    status = 401
                self.send_response(status)
                for name, value in answer.headers.items():
                    self.send_header(name, value)
                if "Content-Length" not in answer.headers:
                    self.send_header("Content-Length", str(len(answer.body)))
                self.end_headers()
                self.wfile.write(answer.body)

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"


@contextmanager
def running() -> Iterator[FakePaperless]:
    fake = FakePaperless()
    # A short poll interval keeps the shutdown after each test quick.
    thread = threading.Thread(
        target=fake.server.serve_forever, args=(0.02,), daemon=True
    )
    thread.start()
    try:
        yield fake
    finally:
        fake.server.shutdown()
        fake.server.server_close()
