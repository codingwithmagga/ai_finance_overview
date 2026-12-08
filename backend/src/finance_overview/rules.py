"""The API of category rules: list, edit, order, and preview them."""

from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from sqlalchemy.orm import Session

from finance_overview import rule_matching
from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.categorizing import (
    categorize_automatically,
    encode_conditions,
    evaluate,
    stored_outcomes,
    stored_rules,
    wanted_outcomes,
)
from finance_overview.rule_matching import AccountCondition, Condition, Conditions
from finance_overview.storage.models import (
    Account,
    Category,
    Rule,
    Transaction,
    current_transactions,
)
from finance_overview.transactions import TransactionItem, item_of

MAX_RULES = 1000
MAX_PREVIEW_ITEMS = 100

RuleId = Annotated[int, Path(ge=1, le=MAX_ID)]
CategoryRef = Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]
_CONDITIONS = TypeAdapter(Conditions)


class RuleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: CategoryRef
    conditions: Conditions
    enabled: bool = True


class RuleChange(BaseModel):
    """Only the fields that are sent change."""

    model_config = ConfigDict(extra="forbid")

    category_id: CategoryRef | None = None
    conditions: Conditions | None = None
    enabled: bool | None = None


class RuleOrder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Every rule exactly once, in the new order.
    rule_ids: Annotated[list[CategoryRef], Field(max_length=MAX_RULES)]


class PreviewRequest(RuleCreate):
    # The rule that the proposal would replace. Without one, it is added last.
    rule_id: CategoryRef | None = None


class RuleView(BaseModel):
    id: int
    enabled: bool
    category_id: int
    conditions: list[Condition]


class PreviewItem(BaseModel):
    transaction: TransactionItem
    # What the transaction would have afterwards.
    new_category_id: int | None


class Preview(BaseModel):
    # Current transactions that the conditions match.
    matching_count: int
    # Of those, the ones that stay as they are because someone decided by hand.
    manual_count: int
    # Automatic assignments that would change, including those that go away.
    changed_count: int
    # The newest of the changed ones.
    items: list[PreviewItem]


router = APIRouter(prefix="/rules")


@router.get("")
def list_rules(session: DatabaseSession) -> list[RuleView]:
    return [_view(rule) for rule in session.scalars(_ordered())]


@router.post("", status_code=201)
def create_rule(data: RuleCreate, session: DatabaseSession) -> RuleView:
    _check_references(session, data.category_id, data.conditions)
    count = session.scalar(sa.select(sa.func.count(Rule.id))) or 0
    if count >= MAX_RULES:
        raise HTTPException(409, "too_many_rules")
    rule = Rule(
        position=count,
        enabled=data.enabled,
        category_id=data.category_id,
        conditions=encode_conditions(data.conditions),
    )
    session.add(rule)
    session.flush()
    categorize_automatically(session)
    session.commit()
    return _view(rule)


@router.put("/order")
def order_rules(data: RuleOrder, session: DatabaseSession) -> list[RuleView]:
    rules = {rule.id: rule for rule in session.scalars(_ordered())}
    if sorted(data.rule_ids) != sorted(rules):
        raise HTTPException(409, "invalid_order")
    for position, rule_id in enumerate(data.rule_ids):
        rules[rule_id].position = position
    session.flush()
    categorize_automatically(session)
    session.commit()
    return [_view(rules[rule_id]) for rule_id in data.rule_ids]


@router.post("/preview")
def preview_rule(data: PreviewRequest, session: DatabaseSession) -> Preview:
    _check_references(session, data.category_id, data.conditions)
    proposal = rule_matching.Rule(
        id=data.rule_id or 0,
        category_id=data.category_id,
        conditions=data.conditions,
        enabled=data.enabled,
    )
    rules = stored_rules(session)
    if data.rule_id is None:
        rules.append(proposal)
    elif data.rule_id in {rule.id for rule in rules}:
        rules = [proposal if rule.id == data.rule_id else rule for rule in rules]
    else:
        raise HTTPException(404, "rule_not_found")

    scope = current_transactions()
    wanted = wanted_outcomes(session, rules, scope)
    stored = stored_outcomes(session, scope)
    changed = sorted(
        (
            transaction_id
            for transaction_id in wanted.keys() | stored.keys()
            if _category(wanted, transaction_id) != _category(stored, transaction_id)
        ),
        reverse=True,
    )
    matching = rule_matching.Rule(0, data.category_id, data.conditions)
    matched = len(evaluate(session, [matching], scope, include_manual=True))
    matched_automatic = len(evaluate(session, [matching], scope))
    shown = session.scalars(
        sa.select(Transaction)
        .where(Transaction.id.in_(changed[:MAX_PREVIEW_ITEMS]))
        .order_by(Transaction.id.desc())
    )
    return Preview(
        matching_count=matched,
        manual_count=matched - matched_automatic,
        changed_count=len(changed),
        items=[
            PreviewItem(
                transaction=item_of(transaction),
                new_category_id=_category(wanted, transaction.id),
            )
            for transaction in shown
        ],
    )


@router.patch("/{rule_id}")
def change_rule(
    rule_id: RuleId, data: RuleChange, session: DatabaseSession
) -> RuleView:
    rule = _existing(session, rule_id)
    category_id = data.category_id if data.category_id is not None else rule.category_id
    conditions = (
        data.conditions
        if data.conditions is not None
        else _CONDITIONS.validate_json(rule.conditions)
    )
    _check_references(session, category_id, conditions)
    rule.category_id = category_id
    rule.conditions = encode_conditions(conditions)
    if data.enabled is not None:
        rule.enabled = data.enabled
    session.flush()
    categorize_automatically(session)
    session.commit()
    return _view(rule)


@router.delete("/{rule_id}", status_code=204)
def delete_rule(rule_id: RuleId, session: DatabaseSession) -> None:
    rule = _existing(session, rule_id)
    # Its automatic assignments go with it; the others rules then apply again.
    session.delete(rule)
    session.flush()
    remaining = session.scalars(_ordered()).all()
    for position, other in enumerate(remaining):
        other.position = position
    session.flush()
    categorize_automatically(session)
    session.commit()


def _ordered() -> sa.Select[tuple[Rule]]:
    return sa.select(Rule).order_by(Rule.position, Rule.id)


def _category(outcomes: dict, transaction_id: int) -> int | None:
    outcome = outcomes.get(transaction_id)
    return None if outcome is None else outcome.category_id


def _existing(session: Session, rule_id: int) -> Rule:
    rule = session.get(Rule, rule_id)
    if rule is None:
        raise HTTPException(404, "rule_not_found")
    return rule


def _check_references(
    session: Session, category_id: int, conditions: Conditions
) -> None:
    if session.get(Category, category_id) is None:
        raise HTTPException(404, "category_not_found")
    for condition in conditions:
        if isinstance(condition, AccountCondition) and (
            session.get(Account, condition.account_id) is None
        ):
            raise HTTPException(404, "account_not_found")


def _view(rule: Rule) -> RuleView:
    return RuleView(
        id=rule.id,
        enabled=rule.enabled,
        category_id=rule.category_id,
        conditions=_CONDITIONS.validate_json(rule.conditions),
    )
