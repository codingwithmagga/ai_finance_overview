import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from finance_overview import __main__ as launcher

TITLE = "<title>Finanzübersicht</title>"


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    urls: list[str] = []
    monkeypatch.setattr(launcher.webbrowser, "open", urls.append)
    return urls


def serve(body: str) -> Iterator[int]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *arguments: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield server.server_port
        server.shutdown()


@pytest.fixture
def running_app() -> Iterator[int]:
    yield from serve(TITLE)


@pytest.fixture
def other_service() -> Iterator[int]:
    yield from serve("<title>Something else</title>")


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_running_app_is_opened_instead_of_started_twice(
    running_app: int, opened: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(launcher.PORT_VARIABLE, str(running_app))
    # A proxy must not be asked about the local server.
    monkeypatch.setenv("http_proxy", "http://proxy.invalid:1")

    launcher.main(["--open-browser"])

    assert opened == [f"http://127.0.0.1:{running_app}/"]


def test_another_service_on_the_port_is_not_opened(
    other_service: int,
    opened: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "index.html").write_text(TITLE)
    monkeypatch.setattr(launcher, "FRONTEND_DIR", tmp_path)
    monkeypatch.setenv(launcher.PORT_VARIABLE, str(other_service))

    with pytest.raises(SystemExit):
        launcher.main(["--open-browser"])

    assert opened == []


def test_browser_opens_once_the_server_answers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "index.html").write_text(TITLE)
    monkeypatch.setattr(launcher, "FRONTEND_DIR", tmp_path)
    port = free_port()
    monkeypatch.setenv(launcher.PORT_VARIABLE, str(port))
    servers: list[launcher.BrowserServer] = []
    answered: list[bool] = []

    class Recorded(launcher.BrowserServer):
        def __init__(self, *arguments: object, **options: object) -> None:
            super().__init__(*arguments, **options)
            servers.append(self)

    def browser(url: str) -> None:
        answered.append(launcher.is_running(url))
        servers[0].should_exit = True

    monkeypatch.setattr(launcher, "BrowserServer", Recorded)
    monkeypatch.setattr(launcher.webbrowser, "open", browser)
    # Never hang the test run if the browser is not opened.
    watchdog = threading.Timer(
        10, lambda: servers and setattr(servers[0], "should_exit", True)
    )
    watchdog.start()

    launcher.main(["--open-browser"])
    watchdog.cancel()

    assert answered == [True]


def test_is_running_is_false_without_a_server() -> None:
    assert not launcher.is_running(f"http://127.0.0.1:{free_port()}/")
