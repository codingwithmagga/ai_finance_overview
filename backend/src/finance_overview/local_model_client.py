"""Asks a language model in Ollama on this computer; no database.

Only the standard library is used. `http.client` never follows redirects and
never uses a proxy from the environment, so a request goes to the fixed loopback
address or nowhere. Ollama can pass requests on to its cloud; such models are
refused before anything is sent.
"""

import http.client
import json
from collections.abc import Sequence
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from finance_overview.config import (
    LOCAL_MODEL_ANSWER_TIMEOUT_SECONDS,
    LOCAL_MODEL_CHECK_TIMEOUT_SECONDS,
    LOCAL_MODEL_CONTEXT_TOKENS,
    LOCAL_MODEL_HOST,
    LOCAL_MODEL_KEEP_ALIVE,
    LOCAL_MODEL_MAX_ANSWER_TOKENS,
    LOCAL_MODEL_MAX_RESPONSE_BYTES,
    LOCAL_MODEL_PORT,
)

CLOUD_TAG_ENDING = "cloud"
DEFAULT_TAG = "latest"


class Problem(StrEnum):
    UNREACHABLE = "local_model_unreachable"
    TIMEOUT = "local_model_timeout"
    NOT_INSTALLED = "local_model_not_installed"
    NOT_LOCAL = "local_model_not_local"
    UNEXPECTED_STATUS = "local_model_unexpected_status"
    INVALID_RESPONSE = "local_model_invalid_response"


class LocalModelError(Exception):
    """A failed request. It names the kind of problem, never what was asked."""

    def __init__(self, problem: Problem) -> None:
        super().__init__(problem.value)
        self.problem = problem


class InstalledModel(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: Annotated[str, Field(strict=True)]
    # Set for a model that Ollama only passes on to another computer.
    remote_host: str | None = None
    remote_model: str | None = None


class InstalledModels(BaseModel):
    model_config = ConfigDict(extra="ignore")

    models: list[InstalledModel]


class Message(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content: Annotated[str, Field(strict=True)]


class ChatAnswer(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: Message
    done: Literal[True]


def is_cloud_name(model: str) -> bool:
    return model.lower().endswith(CLOUD_TAG_ENDING)


def require_local(model: str) -> None:
    """Refuse a model that is not installed on, or would leave, this computer."""
    if is_cloud_name(model):
        raise LocalModelError(Problem.NOT_LOCAL)
    body = _request("GET", "/api/tags", None, LOCAL_MODEL_CHECK_TIMEOUT_SECONDS)
    wanted = model if ":" in model else f"{model}:{DEFAULT_TAG}"
    for installed in _validated(InstalledModels, body).models:
        if installed.name == wanted:
            if installed.remote_host or installed.remote_model:
                raise LocalModelError(Problem.NOT_LOCAL)
            return
    raise LocalModelError(Problem.NOT_INSTALLED)


def choose(model: str, prompt: str, count: int, labels: Sequence[str]) -> list[str]:
    """One of the labels for each of the numbered entries in the prompt."""
    keys = [str(number) for number in range(1, count + 1)]
    question = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "think": False,
        "keep_alive": LOCAL_MODEL_KEEP_ALIVE,
        # Ollama lets the model write nothing but one label per entry.
        "format": {
            "type": "object",
            "properties": {
                key: {"type": "string", "enum": list(labels)} for key in keys
            },
            "required": keys,
        },
        "options": {
            "temperature": 0,
            "num_ctx": LOCAL_MODEL_CONTEXT_TOKENS,
            "num_predict": LOCAL_MODEL_MAX_ANSWER_TOKENS,
        },
    }
    body = _request("POST", "/api/chat", question, LOCAL_MODEL_ANSWER_TIMEOUT_SECONDS)
    answer = _decode(_validated(ChatAnswer, body).message.content)
    if not isinstance(answer, dict) or answer.keys() != set(keys):
        raise LocalModelError(Problem.INVALID_RESPONSE)
    chosen = [answer[key] for key in keys]
    if not all(isinstance(label, str) and label in labels for label in chosen):
        raise LocalModelError(Problem.INVALID_RESPONSE)
    return chosen


def connect(timeout: float) -> http.client.HTTPConnection:
    return http.client.HTTPConnection(
        LOCAL_MODEL_HOST, LOCAL_MODEL_PORT, timeout=timeout
    )


def _request(method: str, path: str, data: object | None, timeout: float) -> bytes:
    connection = connect(timeout)
    try:
        connection.request(
            method,
            path,
            body=None if data is None else json.dumps(data).encode(),
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "finance-overview",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            raise LocalModelError(Problem.UNEXPECTED_STATUS)
        body = response.read(LOCAL_MODEL_MAX_RESPONSE_BYTES + 1)
    except TimeoutError as error:
        raise LocalModelError(Problem.TIMEOUT) from error
    except http.client.HTTPException as error:
        raise LocalModelError(Problem.INVALID_RESPONSE) from error
    except OSError as error:
        raise LocalModelError(Problem.UNREACHABLE) from error
    finally:
        connection.close()
    if len(body) > LOCAL_MODEL_MAX_RESPONSE_BYTES:
        raise LocalModelError(Problem.INVALID_RESPONSE)
    return body


def _validated[M: BaseModel](model: type[M], body: bytes) -> M:
    try:
        return model.model_validate(_decode(body))
    # The cause would quote the answer, which may repeat private text.
    except ValidationError:
        raise LocalModelError(Problem.INVALID_RESPONSE) from None


def _decode(body: bytes | str) -> object:
    try:
        return json.loads(body)
    except (ValueError, RecursionError):
        raise LocalModelError(Problem.INVALID_RESPONSE) from None
