"""A stand-in for the price service on the loopback interface.

It serves invented answers only and records the paths it was asked for.
"""

import http.client
import json
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

from finance_overview import price_client

KEY = "invented.price-key_1"


def listing(isin: str, **changes: object) -> dict[str, object]:
    """One search result as the service writes it."""
    return {
        "Code": "INVT",
        "Exchange": "XETRA",
        "Name": "Invented World ETF",
        "Type": "ETF",
        "Country": "Germany",
        "Currency": "EUR",
        "ISIN": isin,
        "isPrimary": False,
        "previousClose": 112.34,
        "previousCloseDate": "2026-07-03",
    } | changes


def day(date: str, close: float, **changes: object) -> dict[str, object]:
    """One day of a series as the service writes it."""
    return {
        "date": date,
        "open": close,
        "high": close + 1,
        "low": close,
        "close": close,
        "adjusted_close": close,
        "volume": 1000,
    } | changes


@dataclass
class Answer:
    status: int = 200
    body: bytes = b"[]"
    headers: dict[str, str] = field(
        default_factory=lambda: {"Content-Type": "application/json"}
    )
    delay: float = 0


class FakePrices:
    def __init__(self) -> None:
        # Search results per ISIN; others get an empty list.
        self.listings: dict[str, list[dict[str, object]]] = {}
        # Daily series per symbol of the service.
        self.series: dict[str, list[dict[str, object]]] = {}
        # Answers per ISIN or symbol that come before the listings.
        self.answers: dict[str, Answer] = {}
        self.requests: list[tuple[str, dict[str, list[str]]]] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 (name given by the base class)
                parts = urlsplit(self.path)
                fake.requests.append((parts.path, parse_qs(parts.query)))
                isin = parts.path.rsplit("/", 1)[-1]
                known = fake.series if "/eod/" in parts.path else fake.listings
                found = json.dumps(known.get(isin, [])).encode()
                answer = fake.answers.get(isin, Answer(body=found))
                time.sleep(answer.delay)
                self.send_response(answer.status)
                for name, value in answer.headers.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(answer.body)

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True

    @property
    def asked(self) -> list[str]:
        return [path.rsplit("/", 1)[-1] for path, _ in self.requests]


@contextmanager
def running(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakePrices]:
    """The stand-in in place of the real host, which no test may reach."""
    fake = FakePrices()
    port = fake.server.server_address[1]
    monkeypatch.setattr(
        price_client,
        "connect",
        lambda: http.client.HTTPConnection("127.0.0.1", port, timeout=0.5),
    )
    thread = threading.Thread(
        target=fake.server.serve_forever, args=(0.02,), daemon=True
    )
    thread.start()
    try:
        yield fake
    finally:
        fake.server.shutdown()
        fake.server.server_close()
