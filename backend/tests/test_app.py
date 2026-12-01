from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from finance_overview.main import CONTENT_SECURITY_POLICY, create_app


def local_client(app: FastAPI) -> TestClient:
    return TestClient(app, base_url="http://127.0.0.1:8000")


@pytest.fixture
def frontend_dir(tmp_path: Path) -> Path:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>Invented</title>")
    (tmp_path / "assets" / "app.js").write_text("// invented")
    return tmp_path


def test_health_reports_ok() -> None:
    response = local_client(create_app()).get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_serves_built_frontend_next_to_api(frontend_dir: Path) -> None:
    client = local_client(create_app(frontend_dir))

    assert "Invented" in client.get("/").text
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/api/health").status_code == 200


def test_unknown_api_path_is_not_answered_with_the_frontend(
    frontend_dir: Path,
) -> None:
    response = local_client(create_app(frontend_dir)).get("/api/unknown")

    assert response.status_code == 404
    assert "Invented" not in response.text


def test_missing_frontend_build_fails(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        create_app(tmp_path / "missing")


@pytest.mark.parametrize("path", ["/", "/api/health", "/api/unknown"])
def test_responses_forbid_other_hosts(frontend_dir: Path, path: str) -> None:
    response = local_client(create_app(frontend_dir)).get(path)

    assert response.headers["content-security-policy"] == CONTENT_SECURITY_POLICY
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("path", ["/docs", "/redoc"])
def test_interactive_api_docs_are_disabled(path: str) -> None:
    # FastAPI's documentation pages load scripts from a CDN.
    assert local_client(create_app()).get(path).status_code == 404


def test_telemetry_cannot_be_enabled_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # Without the opt-out, startup tries to set up an exporter. As none is
    # installed here, FastAPI only logs a warning about that attempt.
    monkeypatch.setenv("FASTAPI_OTEL_AUTO_CONFIGURE", "true")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://telemetry.invalid")

    with local_client(create_app()) as client:
        assert client.get("/api/health").status_code == 200

    assert "telemetry" not in caplog.text.lower()
