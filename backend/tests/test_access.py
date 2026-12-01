from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect

from finance_overview.main import SECURITY_HEADERS, create_app

BASE = "http://127.0.0.1:8123"


@pytest.fixture
def app() -> FastAPI:
    app = create_app(port=8123)

    @app.api_route("/api/invented", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def invented() -> dict[str, str]:
        return {"status": "ok"}

    @app.websocket("/api/socket")
    async def socket(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.close()

    return app


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app, base_url=BASE)


@pytest.mark.parametrize("host", ["127.0.0.1:8123", "localhost:8123"])
def test_local_hosts_are_accepted(client: TestClient, host: str) -> None:
    assert client.get("/api/health", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize(
    "host",
    [
        "attacker.invalid",
        "attacker.invalid:8123",
        "127.0.0.1.attacker.invalid:8123",
        "127.0.0.1",
        "127.0.0.1:9999",
        "localhost.:8123",
        "[::1]:8123",
        "user@127.0.0.1:8123",
        "",
    ],
)
@pytest.mark.parametrize("method", ["GET", "POST"])
def test_foreign_host_is_rejected(client: TestClient, host: str, method: str) -> None:
    response = client.request(
        method, "/api/invented", headers={"Host": host, "Origin": BASE}
    )

    assert response.status_code == 400
    assert response.json() == {"detail": "invalid_host"}


def test_repeated_host_is_rejected(client: TestClient) -> None:
    headers = [("Host", "127.0.0.1:8123"), ("Host", "attacker.invalid")]

    assert client.get("/api/health", headers=headers).status_code == 400


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("host", ["127.0.0.1:8123", "localhost:8123"])
def test_own_origin_may_change_state(
    client: TestClient, method: str, host: str
) -> None:
    headers = {"Host": host, "Origin": f"http://{host}"}

    assert client.request(method, "/api/invented", headers=headers).status_code == 200


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize(
    "origin",
    [
        None,
        "null",
        "http://attacker.invalid",
        "https://127.0.0.1:8123",
        "http://127.0.0.1:9999",
        "http://localhost:8123",
        "http://127.0.0.1:8123.attacker.invalid",
    ],
)
def test_foreign_or_missing_origin_cannot_change_state(
    client: TestClient, method: str, origin: str | None
) -> None:
    headers = {} if origin is None else {"Origin": origin}

    response = client.request(method, "/api/invented", headers=headers)

    assert response.status_code == 403
    assert response.json() == {"detail": "invalid_origin"}


def test_repeated_origin_is_rejected(client: TestClient) -> None:
    headers = [("Origin", BASE), ("Origin", "http://attacker.invalid")]

    assert client.post("/api/invented", headers=headers).status_code == 403


def test_reading_needs_no_origin(client: TestClient) -> None:
    assert client.get("/api/invented").status_code == 200


@pytest.mark.parametrize("host", ["attacker.invalid", "127.0.0.1:8123"])
def test_rejections_carry_the_security_headers(client: TestClient, host: str) -> None:
    response = client.post("/api/invented", headers={"Host": host})

    assert response.status_code >= 400
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value


def test_static_files_are_protected(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<!doctype html><title>Invented</title>")
    client = TestClient(create_app(tmp_path, port=8123), base_url=BASE)

    response = client.get("/", headers={"Host": "attacker.invalid"})

    assert response.status_code == 400
    assert "Invented" not in response.text


@pytest.mark.parametrize(
    "headers",
    [{}, {"Origin": "http://attacker.invalid"}, {"Host": "attacker.invalid"}],
)
def test_foreign_websockets_are_rejected(
    client: TestClient, headers: dict[str, str]
) -> None:
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(
            "/api/socket", headers={"Host": "127.0.0.1:8123"} | headers
        ),
    ):
        pass


def test_own_websocket_is_accepted(client: TestClient) -> None:
    headers = {"Host": "127.0.0.1:8123", "Origin": BASE}

    with client.websocket_connect("/api/socket", headers=headers):
        pass
