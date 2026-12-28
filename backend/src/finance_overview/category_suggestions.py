"""Category suggestions from a local language model: settings, the run, its API.

Off by default. A run asks the model once per payee without a category, in a
thread of its own. Nothing is categorized here: the user confirms a suggestion
through the ordinary assignment by hand. Suggestions live in memory only, so
they are gone when the app ends.
"""

import json
import logging
import threading
from dataclasses import asdict, dataclass
from enum import StrEnum
from itertools import batched, count
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.orm import Session

from finance_overview import local_model_client
from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.config import (
    LOCAL_MODEL_BATCH_SIZE,
    LOCAL_MODEL_DEFAULT_NAME,
    LOCAL_MODEL_MAX_NAME_LENGTH,
)
from finance_overview.local_model_client import LocalModelError, Problem
from finance_overview.storage.models import Category, Setting, Transaction
from finance_overview.suggestion_prompt import (
    UNKNOWN,
    CategoryName,
    Payee,
    PayeeKey,
    TooManyCategories,
    key_of,
    labels_of,
    payee_of,
    prompt_for,
)
from finance_overview.transaction_search import uncategorized_transactions
from finance_overview.transactions import MAX_BULK, TransactionItem, item_of

SETTINGS_KEY = "local_model"
EXAMPLES_PER_SUGGESTION = 3
logger = logging.getLogger("uvicorn.error")


class Refusal(StrEnum):
    DISABLED = "local_model_disabled"
    TOO_MANY_CATEGORIES = "local_model_too_many_categories"
    # Anything unforeseen; the log names the kind of error only.
    FAILED = "local_model_failed"


class SuggestionsRefused(Exception):
    def __init__(self, reason: Refusal) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(frozen=True)
class ModelSettings:
    enabled: bool = False
    model: str = LOCAL_MODEL_DEFAULT_NAME


class RunState(StrEnum):
    IDLE = "idle"
    RUNNING = "running"
    CANCELLING = "cancelling"


@dataclass(frozen=True)
class Answer:
    id: int
    # None if the model saw no hint.
    category_id: int | None
    rejected: bool = False


@dataclass(frozen=True)
class Progress:
    state: RunState = RunState.IDLE
    done: int = 0
    total: int = 0
    problem: str | None = None


def load_settings(session: Session) -> ModelSettings:
    stored = session.get(Setting, SETTINGS_KEY)
    return (
        ModelSettings() if stored is None else ModelSettings(**json.loads(stored.value))
    )


def open_payees(session: Session) -> dict[PayeeKey, list[Transaction]]:
    """The transactions without a category by payee, the most frequent first."""
    groups: dict[PayeeKey, list[Transaction]] = {}
    for transaction in uncategorized_transactions(session):
        key = key_of(
            transaction.counterparty_name, transaction.purpose, transaction.amount_minor
        )
        if key is not None:
            groups.setdefault(key, []).append(transaction)
    return dict(sorted(groups.items(), key=lambda group: -len(group[1])))


class SuggestionRunner:
    """The one run of this app and what it has found so far."""

    def __init__(self, engine: sa.Engine) -> None:
        self._engine = engine
        self._lock = threading.Lock()
        self._ids = count(1)
        self._progress = Progress()
        self._answers: dict[PayeeKey, Answer] = {}
        # The model and categories that the answers come from.
        self._basis: object = None
        self._thread: threading.Thread | None = None

    def snapshot(self) -> tuple[Progress, dict[PayeeKey, Answer]]:
        with self._lock:
            return self._progress, dict(self._answers)

    def start(self) -> None:
        """Ask for every payee without an answer; a running run just goes on."""
        with self._lock:
            if self._progress.state is not RunState.IDLE:
                return
            self._progress = Progress(RunState.RUNNING)
        try:
            model, labels, questions = self._prepare()
        except BaseException:
            with self._lock:
                self._progress = Progress()
            raise
        with self._lock:
            # A cancellation during the preparation stays in force.
            self._progress = Progress(self._progress.state, total=len(questions))
        self._thread = threading.Thread(
            target=self._run, args=(model, labels, questions), daemon=True
        )
        self._thread.start()

    def cancel(self) -> None:
        """Stop after the running question; what was answered is kept."""
        with self._lock:
            if self._progress.state is RunState.RUNNING:
                self._progress = Progress(
                    RunState.CANCELLING, self._progress.done, self._progress.total
                )

    def reject(self, answer_id: int) -> bool:
        with self._lock:
            for key, answer in self._answers.items():
                if answer.id == answer_id:
                    self._answers[key] = Answer(answer.id, answer.category_id, True)
                    return True
        return False

    def wait(self, timeout: float) -> None:
        """Until the current run ended; for tests."""
        if self._thread is not None:
            self._thread.join(timeout)

    def _prepare(self) -> tuple[str, dict[str, int], list[tuple[PayeeKey, Payee]]]:
        with Session(self._engine) as session:
            settings = load_settings(session)
            if not settings.enabled:
                raise SuggestionsRefused(Refusal.DISABLED)
            rows = session.execute(
                sa.select(Category.id, Category.name, Category.parent_id).order_by(
                    Category.id
                )
            )
            labels = labels_of([CategoryName(*row) for row in rows])
            payees = {
                key: payee_of(
                    group[0].counterparty_name,
                    group[0].purpose,
                    group[0].amount_minor,
                )
                for key, group in open_payees(session).items()
            }
        try:
            prompt_for([], labels)
        except TooManyCategories:
            raise SuggestionsRefused(Refusal.TOO_MANY_CATEGORIES) from None
        # No database session is open while the model is asked.
        local_model_client.require_local(settings.model)
        with self._lock:
            basis = (settings.model, tuple(labels.items()))
            if basis != self._basis:
                # Other choices may give other answers, also for rejected ones.
                self._answers.clear()
                self._basis = basis
            questions = [
                (key, payee)
                for key, payee in payees.items()
                if payee is not None and key not in self._answers
            ]
        return settings.model, labels, questions

    def _run(
        self,
        model: str,
        labels: dict[str, int],
        questions: list[tuple[PayeeKey, Payee]],
    ) -> None:
        problem: str | None = None
        try:
            for batch in batched(questions, LOCAL_MODEL_BATCH_SIZE):
                with self._lock:
                    if self._progress.state is RunState.CANCELLING:
                        break
                prompt = prompt_for([payee for _, payee in batch], labels)
                chosen = local_model_client.choose(
                    model, prompt, len(batch), [*labels, UNKNOWN]
                )
                self._keep([key for key, _ in batch], [labels.get(c) for c in chosen])
        except LocalModelError as error:
            problem = error.problem.value
        # A run must never end without saying so. The message is left out, as
        # it may quote a transaction.
        except Exception as error:
            logger.error("Category suggestions failed: %s", type(error).__name__)
            problem = Refusal.FAILED.value
        finally:
            with self._lock:
                self._progress = Progress(
                    RunState.IDLE, self._progress.done, self._progress.total, problem
                )

    def _keep(self, keys: list[PayeeKey], category_ids: list[int | None]) -> None:
        with self._lock:
            for key, category_id in zip(keys, category_ids, strict=True):
                self._answers[key] = Answer(next(self._ids), category_id)
            self._progress = Progress(
                self._progress.state,
                self._progress.done + len(keys),
                self._progress.total,
            )


def suggestion_runner(request: Request) -> SuggestionRunner:
    return request.app.state.suggestion_runner


Runner = Annotated[SuggestionRunner, Depends(suggestion_runner)]


class ModelSettingsView(BaseModel):
    enabled: bool
    model: str


class ModelSettingsChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    model: Annotated[
        str,
        StringConstraints(
            min_length=1,
            max_length=LOCAL_MODEL_MAX_NAME_LENGTH,
            pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$",
        ),
    ]


class SuggestionView(BaseModel):
    id: int
    category_id: int
    # At most as many as one assignment may name; the rest shows up afterwards.
    transaction_ids: list[int]
    # The newest ones, to judge the suggestion by.
    examples: list[TransactionItem]


class SuggestionsView(BaseModel):
    enabled: bool
    state: RunState
    # Payees asked in the current or last run.
    done: int
    total: int
    # Why the last run ended early.
    problem: str | None
    # Payees without a category that were not asked yet.
    open_count: int
    # Payees for which the model saw no hint.
    unknown_count: int
    items: list[SuggestionView]


router = APIRouter()


@router.get("/local-model")
def read_model_settings(session: DatabaseSession) -> ModelSettingsView:
    return ModelSettingsView(**asdict(load_settings(session)))


@router.put("/local-model")
def change_model_settings(
    data: ModelSettingsChange, session: DatabaseSession, runner: Runner
) -> ModelSettingsView:
    if local_model_client.is_cloud_name(data.model):
        raise HTTPException(409, Problem.NOT_LOCAL)
    settings = ModelSettings(data.enabled, data.model)
    session.merge(Setting(key=SETTINGS_KEY, value=json.dumps(asdict(settings))))
    session.commit()
    if not settings.enabled:
        runner.cancel()
    return ModelSettingsView(**asdict(settings))


@router.get("/category-suggestions")
def read_suggestions(session: DatabaseSession, runner: Runner) -> SuggestionsView:
    return _view(session, runner)


@router.post("/category-suggestions/run")
def start_suggestions(session: DatabaseSession, runner: Runner) -> SuggestionsView:
    try:
        runner.start()
    except SuggestionsRefused as refused:
        raise HTTPException(409, refused.reason) from None
    except LocalModelError as error:
        raise HTTPException(502, error.problem) from None
    return _view(session, runner)


@router.delete("/category-suggestions/run")
def cancel_suggestions(session: DatabaseSession, runner: Runner) -> SuggestionsView:
    runner.cancel()
    return _view(session, runner)


@router.post("/category-suggestions/{suggestion_id}/reject")
def reject_suggestion(
    suggestion_id: Annotated[int, Path(ge=1, le=MAX_ID)],
    session: DatabaseSession,
    runner: Runner,
) -> SuggestionsView:
    if not runner.reject(suggestion_id):
        raise HTTPException(404, "suggestion_not_found")
    return _view(session, runner)


def _view(session: Session, runner: SuggestionRunner) -> SuggestionsView:
    enabled = load_settings(session).enabled
    progress, answers = runner.snapshot()
    # What was categorized elsewhere since is no longer open, so it drops out.
    payees = open_payees(session) if enabled else {}
    known = set(session.scalars(sa.select(Category.id)))
    items = [
        SuggestionView(
            id=answers[key].id,
            category_id=answers[key].category_id,
            transaction_ids=[t.id for t in group[:MAX_BULK]],
            examples=[item_of(t) for t in group[:EXAMPLES_PER_SUGGESTION]],
        )
        for key, group in payees.items()
        if key in answers
        and not answers[key].rejected
        and answers[key].category_id in known
    ]
    return SuggestionsView(
        enabled=enabled,
        state=progress.state,
        done=progress.done,
        total=progress.total,
        problem=progress.problem,
        open_count=sum(key not in answers for key in payees),
        unknown_count=sum(
            key in answers and answers[key].category_id is None for key in payees
        ),
        items=items,
    )
