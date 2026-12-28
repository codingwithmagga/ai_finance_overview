"""Requests to the local model against a stand-in with invented answers."""

import http.client
import json
import socket
from collections.abc import Iterator

import pytest
from fake_local_model import MODEL, FakeModel, running

from finance_overview import local_model_client
from finance_overview.local_model_client import LocalModelError, Problem

LABELS = ["Tiere", "Kleidung", "unklar"]
PROMPT = "Frage\nKategorien\n1. Ausgabe | Tierarzt | -\n2. Ausgabe | Schuhe | -"


@pytest.fixture
def model(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeModel]:
    with running(monkeypatch) as fake:
        yield fake


def problem_of(action) -> Problem:
    with pytest.raises(LocalModelError) as caught:
        action()
    return caught.value.problem


def ask() -> list[str]:
    return local_model_client.choose(MODEL, PROMPT, 2, LABELS)


def content(answer: object) -> bytes:
    return json.dumps(
        {"message": {"content": json.dumps(answer)}, "done": True}
    ).encode()


def test_returns_one_label_per_entry(model: FakeModel) -> None:
    model.labels = {"Tierarzt": "Tiere", "Schuhe": "Kleidung"}

    assert ask() == ["Tiere", "Kleidung"]

    question = model.questions[0]
    assert question["model"] == MODEL
    assert question["stream"] is False
    assert question["format"]["properties"]["2"]["enum"] == LABELS


@pytest.mark.parametrize(
    "raw",
    [
        b"no json",
        b"[]",
        b'{"message": {"content": "no json"}, "done": true}',
        b'{"message": {"content": "{}"}, "done": false}',
        content({"1": "Tiere"}),
        content({"1": "Tiere", "2": "Erfunden"}),
        content({"1": "Tiere", "2": 3}),
        content({"1": "Tiere", "2": "Tiere", "3": "Tiere"}),
        content(["Tiere", "Tiere"]),
        b"[" * 100_000,
        b" " * (local_model_client.LOCAL_MODEL_MAX_RESPONSE_BYTES + 1),
    ],
)
def test_refuses_an_unusable_answer(model: FakeModel, raw: bytes) -> None:
    model.answers["/api/chat"] = (200, raw)

    assert problem_of(ask) is Problem.INVALID_RESPONSE


@pytest.mark.parametrize("status", [302, 404, 500])
def test_reports_another_status(model: FakeModel, status: int) -> None:
    model.answers["/api/chat"] = (status, b"{}")

    assert problem_of(ask) is Problem.UNEXPECTED_STATUS


def test_gives_up_on_a_slow_answer(
    model: FakeModel, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(local_model_client, "LOCAL_MODEL_ANSWER_TIMEOUT_SECONDS", 0.05)
    model.delay = 0.3

    assert problem_of(ask) is Problem.TIMEOUT


def test_reports_that_nothing_listens(monkeypatch: pytest.MonkeyPatch) -> None:
    with socket.socket() as unused:
        unused.bind(("127.0.0.1", 0))
        port = unused.getsockname()[1]
        monkeypatch.setattr(
            local_model_client,
            "connect",
            lambda timeout: http.client.HTTPConnection("127.0.0.1", port, timeout=1),
        )
        assert problem_of(ask) is Problem.UNREACHABLE


def test_accepts_an_installed_model(model: FakeModel) -> None:
    model.models = [{"name": "invented:latest"}, {"name": MODEL}]

    local_model_client.require_local(MODEL)
    local_model_client.require_local("invented")


@pytest.mark.parametrize(
    ("name", "models", "problem"),
    [
        (MODEL, [], Problem.NOT_INSTALLED),
        ("qwen3.5", [{"name": MODEL}], Problem.NOT_INSTALLED),
        ("big:cloud", [{"name": "big:cloud"}], Problem.NOT_LOCAL),
        ("big:120b-Cloud", [{"name": "big:120b-Cloud"}], Problem.NOT_LOCAL),
        (
            "mine:latest",
            [{"name": "mine:latest", "remote_host": "https://invented.example"}],
            Problem.NOT_LOCAL,
        ),
        (
            "mine:latest",
            [{"name": "mine:latest", "remote_model": "big"}],
            Problem.NOT_LOCAL,
        ),
    ],
)
def test_refuses_a_missing_or_remote_model(
    model: FakeModel, name: str, models: list[dict[str, object]], problem: Problem
) -> None:
    model.models = models

    assert problem_of(lambda: local_model_client.require_local(name)) is problem
    assert model.questions == []


def test_the_address_is_this_computer() -> None:
    assert local_model_client.LOCAL_MODEL_HOST == "127.0.0.1"
