"""Assign categories: manual decisions first, then the first matching rule.

A manual assignment is never touched by rules. Rules only create, change, or
remove assignments whose source is the rules, and applying them again gives the
same result. Nothing here commits: the caller does.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

import sqlalchemy as sa
from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from finance_overview import rule_matching
from finance_overview.rule_matching import Conditions, Facts
from finance_overview.storage.models import (
    AssignmentSource,
    Category,
    CategoryAssignment,
    Contract,
    Rule,
    Transaction,
)

_CONDITIONS = TypeAdapter(Conditions)


@dataclass(frozen=True)
class Outcome:
    category_id: int
    rule_id: int


def encode_conditions(conditions: Conditions) -> str:
    return _CONDITIONS.dump_json(conditions).decode()


def stored_rules(session: Session) -> list[rule_matching.Rule]:
    """All rules in their order, ready for matching."""
    rows = session.scalars(sa.select(Rule).order_by(Rule.position, Rule.id))
    return [
        rule_matching.Rule(
            id=row.id,
            category_id=row.category_id,
            conditions=_CONDITIONS.validate_json(row.conditions),
            enabled=row.enabled,
        )
        for row in rows
    ]


def evaluate(
    session: Session,
    rules: Sequence[rule_matching.Rule],
    scope: sa.ColumnElement[bool],
    include_manual: bool = False,
) -> dict[int, Outcome]:
    """The rule outcome of every transaction in scope that no one decided by hand.

    Transactions that no rule matches are left out. Rules ignore manual
    decisions; only a preview asks what they would match nonetheless.
    """
    manual = sa.exists().where(
        CategoryAssignment.transaction_id == Transaction.id,
        CategoryAssignment.source == AssignmentSource.MANUAL,
    )
    query = sa.select(
        Transaction.id,
        Transaction.account_id,
        Transaction.amount_minor,
        Transaction.currency,
        Transaction.counterparty_name,
        Transaction.counterparty_iban,
        Transaction.purpose,
        Transaction.creditor_id,
    ).where(scope, sa.true() if include_manual else ~manual)
    outcomes: dict[int, Outcome] = {}
    for transaction_id, *values in session.execute(query):
        rule = rule_matching.first_matching_rule(rules, Facts(*values))
        if rule is not None:
            outcomes[transaction_id] = Outcome(rule.category_id, rule.id)
    return outcomes


def stored_outcomes(
    session: Session, scope: sa.ColumnElement[bool]
) -> dict[int, Outcome]:
    """The assignments that rules made so far, for transactions in scope."""
    query = (
        sa.select(
            CategoryAssignment.transaction_id,
            CategoryAssignment.category_id,
            CategoryAssignment.rule_id,
        )
        .join(Transaction, Transaction.id == CategoryAssignment.transaction_id)
        .where(scope, CategoryAssignment.source == AssignmentSource.RULE)
    )
    return {
        transaction_id: Outcome(category_id, rule_id)
        for transaction_id, category_id, rule_id in session.execute(query)
    }


def apply_rules(session: Session, scope: sa.ColumnElement[bool] | None = None) -> None:
    """Bring the rule assignments of the transactions in scope up to date."""
    scope = sa.true() if scope is None else scope
    wanted = evaluate(session, stored_rules(session), scope)
    stored = stored_outcomes(session, scope)
    for transaction_id in stored.keys() - wanted.keys():
        session.execute(
            sa.delete(CategoryAssignment).where(
                CategoryAssignment.transaction_id == transaction_id
            )
        )
    for transaction_id, outcome in wanted.items():
        if stored.get(transaction_id) == outcome:
            continue
        if transaction_id in stored:
            session.execute(
                sa.update(CategoryAssignment)
                .where(CategoryAssignment.transaction_id == transaction_id)
                .values(category_id=outcome.category_id, rule_id=outcome.rule_id)
            )
        else:
            session.add(
                CategoryAssignment(
                    transaction_id=transaction_id,
                    category_id=outcome.category_id,
                    source=AssignmentSource.RULE,
                    rule_id=outcome.rule_id,
                )
            )
    session.flush()


def assign_manually(
    session: Session, transactions: Collection[Transaction], category_id: int | None
) -> None:
    """Decide by hand, or with no category hand the decision back to the rules."""
    now = datetime.now(UTC)
    for transaction in transactions:
        if category_id is None:
            if transaction.assignment is None or (
                transaction.assignment.source is not AssignmentSource.MANUAL
            ):
                continue
            transaction.assignment = None
        elif transaction.assignment is None:
            transaction.assignment = CategoryAssignment(
                category_id=category_id, source=AssignmentSource.MANUAL
            )
        else:
            transaction.assignment.category_id = category_id
            transaction.assignment.source = AssignmentSource.MANUAL
            transaction.assignment.rule_id = None
        # Undoing the import that brought it in then asks first.
        transaction.changed_manually_at = now
    session.flush()
    if category_id is None:
        apply_rules(session, Transaction.id.in_([t.id for t in transactions]))


def move_to_replacement(
    session: Session, category: Category, replacement: Category
) -> tuple[int, int]:
    """Delete a category with its subcategories; what used them moves on.

    Returns the number of moved transactions and rules.
    """
    doomed = [
        category.id,
        *session.scalars(
            sa.select(Category.id).where(Category.parent_id == category.id)
        ),
    ]
    moved_transactions = session.execute(
        sa.update(CategoryAssignment)
        .where(CategoryAssignment.category_id.in_(doomed))
        .values(category_id=replacement.id)
    ).rowcount
    moved_rules = session.execute(
        sa.update(Rule)
        .where(Rule.category_id.in_(doomed))
        .values(category_id=replacement.id)
    ).rowcount
    # Contracts are not counted: their category only groups them.
    session.execute(
        sa.update(Contract)
        .where(Contract.category_id.in_(doomed))
        .values(category_id=replacement.id)
    )
    session.execute(sa.delete(Category).where(Category.parent_id == category.id))
    session.execute(sa.delete(Category).where(Category.id == category.id))
    session.flush()
    return moved_transactions, moved_rules
