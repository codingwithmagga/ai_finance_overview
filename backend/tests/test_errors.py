import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from finance_overview.main import SECURITY_HEADERS, create_app

BASE = "http://127.0.0.1:8000"
PRIVATE = "Invented Person"


@pytest.fixture
def app() -> FastAPI:
    app = create_app()

    @app.get("/api/crash")
    def crash() -> None:
        raise ValueError(PRIVATE)

    @app.get("/api/number")
    def number(value: int) -> int:
        return value

    return app


def test_unexpected_errors_reveal_no_values(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    response = TestClient(app, base_url=BASE).get("/api/crash")

    assert response.status_code == 500
    assert response.json() == {"detail": "internal_error"}
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value
    # The log still tells what failed and where.
    assert "ValueError" in caplog.text
    assert "in crash" in caplog.text
    assert PRIVATE not in caplog.text


def test_invalid_input_is_not_repeated(app: FastAPI) -> None:
    response = TestClient(app, base_url=BASE).get(
        "/api/number", params={"value": PRIVATE}
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": [{"loc": ["query", "value"], "type": "int_parsing"}]
    }
