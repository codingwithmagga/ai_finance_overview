"""A stand-in for Ollama on the loopback interface with invented answers."""

import http.client
import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from finance_overview import local_model_client

MODEL = "qwen3.5:4b"


class FakeModel:
    def __init__(self) -> None:
        self.models: list[dict[str, object]] = [{"name": MODEL}]
        # The label for an entry that contains the text; others are unknown.
        self.labels: dict[str, str] = {}
        self.questions: list[dict] = []
        # Raw answers that come before the ones above, by path.
        self.answers: dict[str, tuple[int, bytes]] = {}
        self.delay = 0.0
        # While cleared, questions wait for their answer.
        self.release = threading.Event()
        self.release.set()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 (name given by the base class)
                self.reply({"models": fake.models})

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers["Content-Length"])
                question = json.loads(self.rfile.read(length))
                fake.questions.append(question)
                fake.release.wait(5)
                self.reply(
                    {
                        "message": {"content": json.dumps(fake.choose(question))},
                        "done": True,
                    }
                )

            def reply(self, body: object) -> None:
                time.sleep(fake.delay)
                status, raw = fake.answers.get(
                    self.path, (200, json.dumps(body).encode())
                )
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True

    def choose(self, question: dict) -> dict[str, str]:
        entries = dict(
            line.split(". ", 1)
            for line in question["messages"][0]["content"].splitlines()[2:]
        )
        return {
            number: next(
                (label for text, label in self.labels.items() if text in entry),
                "unklar",
            )
            for number, entry in entries.items()
        }

    @property
    def asked(self) -> str:
        return "\n".join(q["messages"][0]["content"] for q in self.questions)


@contextmanager
def running(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeModel]:
    """The stand-in in place of the real Ollama, which no test may reach."""
    fake = FakeModel()
    port = fake.server.server_address[1]
    monkeypatch.setattr(
        local_model_client,
        "connect",
        lambda timeout: http.client.HTTPConnection(
            "127.0.0.1", port, timeout=min(timeout, 3)
        ),
    )
    thread = threading.Thread(
        target=fake.server.serve_forever, args=(0.02,), daemon=True
    )
    thread.start()
    try:
        yield fake
    finally:
        fake.release.set()
        fake.server.shutdown()
        fake.server.server_close()
