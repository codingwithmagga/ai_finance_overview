from pathlib import Path
from typing import Any

import pytest

from finance_overview import __main__ as launcher


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(launcher.uvicorn, "run", lambda app, **kw: calls.append(kw))
    monkeypatch.delenv(launcher.PORT_VARIABLE, raising=False)
    return calls


@pytest.fixture
def built_frontend(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "index.html").write_text("<!doctype html>")
    monkeypatch.setattr(launcher, "FRONTEND_DIR", tmp_path)
    return tmp_path


@pytest.mark.usefixtures("built_frontend")
def test_listens_on_loopback_only(
    started: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOST", "0.0.0.0")  # noqa: S104 - must have no effect
    monkeypatch.setenv("UVICORN_HOST", "0.0.0.0")  # noqa: S104

    launcher.main([])

    assert started == [{"host": "127.0.0.1", "port": launcher.DEFAULT_PORT}]


@pytest.mark.usefixtures("built_frontend")
def test_port_is_configurable(
    started: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(launcher.PORT_VARIABLE, "8123")

    launcher.main([])

    assert started[0]["port"] == 8123


@pytest.mark.usefixtures("built_frontend")
@pytest.mark.parametrize("value", ["", "abc", "0", "65536"])
def test_invalid_port_stops_the_start(
    started: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv(launcher.PORT_VARIABLE, value)

    with pytest.raises(SystemExit, match=launcher.PORT_VARIABLE):
        launcher.main([])
    assert started == []


def test_missing_build_explains_what_to_do(
    started: list[dict[str, Any]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(launcher, "FRONTEND_DIR", tmp_path / "missing")

    with pytest.raises(SystemExit, match="npm run build"):
        launcher.main([])
    assert started == []
