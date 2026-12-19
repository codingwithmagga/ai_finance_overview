"""Assign categories: manual decisions first, then contracts, then rules.

A manual assignment is never touched automatically. A contract with a category
passes it on to the payments of its linked series; the first matching rule
categorizes the rest. Only assignments whose source is a contract or a rule
are created, changed, or removed automatically, and applying them again gives
the same result. Nothing here commits: the caller does.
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
    ContractSeries,
    RecurringMember,
    Rule,
    Transaction,
)

_CONDITIONS = TypeAdapter(Conditions)


@dataclass(frozen=True)
class Outcome:
    category_id: int
    # None for an outcome through a contract.
    rule_id: int | None

    @property
    def source(self) -> AssignmentSource:
        if self.rule_id is None:
            return AssignmentSource.CONTRACT
        return AssignmentSource.RULE


def _manual() -> sa.ColumnElement[bool]:
    return sa.exists().where(
        CategoryAssignment.transaction_id == Transaction.id,
        CategoryAssignment.source == AssignmentSource.MANUAL,
    )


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
    query = sa.select(
        Transaction.id,
        Transaction.account_id,
        Transaction.amount_minor,
        Transaction.currency,
        Transaction.counterparty_name,
        Transaction.counterparty_iban,
        Transaction.purpose,
        Transaction.creditor_id,
    ).where(scope, sa.true() if include_manual else ~_manual())
    outcomes: dict[int, Outcome] = {}
    for transaction_id, *values in session.execute(query):
        rule = rule_matching.first_matching_rule(rules, Facts(*values))
        if rule is not None:
            outcomes[transaction_id] = Outcome(rule.category_id, rule.id)
    return outcomes


def contract_outcomes(
    session: Session, scope: sa.ColumnElement[bool]
) -> dict[int, Outcome]:
    """The contract category of every transaction in scope that pays for one.

    Manual decisions are left out: they win over contracts.
    """
    query = (
        sa.select(Transaction.id, Contract.category_id)
        .join(RecurringMember, RecurringMember.transaction_id == Transaction.id)
        .join(ContractSeries, ContractSeries.series_id == RecurringMember.series_id)
        .join(Contract, Contract.id == ContractSeries.contract_id)
        .where(scope, Contract.category_id.is_not(None), ~_manual())
    )
    return {
        transaction_id: Outcome(category_id, None)
        for transaction_id, category_id in session.execute(query)
    }


def wanted_outcomes(
    session: Session,
    rules: Sequence[rule_matching.Rule],
    scope: sa.ColumnElement[bool],
) -> dict[int, Outcome]:
    """What the transactions in scope should have automatically: contracts win."""
    return evaluate(session, rules, scope) | contract_outcomes(session, scope)


def stored_outcomes(
    session: Session, scope: sa.ColumnElement[bool]
) -> dict[int, Outcome]:
    """The assignments made automatically so far, for transactions in scope."""
    query = (
        sa.select(
            CategoryAssignment.transaction_id,
            CategoryAssignment.category_id,
            CategoryAssignment.rule_id,
        )
        .join(Transaction, Transaction.id == CategoryAssignment.transaction_id)
        .where(scope, CategoryAssignment.source != AssignmentSource.MANUAL)
    )
    return {
        transaction_id: Outcome(category_id, rule_id)
        for transaction_id, category_id, rule_id in session.execute(query)
    }


def categorize_automatically(
    session: Session, scope: sa.ColumnElement[bool] | None = None
) -> None:
    """Bring the contract and rule assignments in scope up to date."""
    scope = sa.true() if scope is None else scope
    wanted = wanted_outcomes(session, stored_rules(session), scope)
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
                .values(
                    category_id=outcome.category_id,
                    source=outcome.source,
                    rule_id=outcome.rule_id,
                )
            )
        else:
            session.add(
                CategoryAssignment(
                    transaction_id=transaction_id,
                    category_id=outcome.category_id,
                    source=outcome.source,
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
    ids = [t.id for t in transactions]
    if category_id is not None:
        _categorize_contracts(session, _paying(ids), category_id)
    categorize_automatically(session, _with_series_peers(ids))


def adopt_series_category(session: Session, contract: Contract) -> None:
    """Give a contract without a category the category of its payments.

    The latest categorized payment of its linked series decides.
    """
    if contract.category_id is not None or not contract.links:
        return
    contract.category_id = session.scalar(
        sa.select(CategoryAssignment.category_id)
        .join(Transaction, Transaction.id == CategoryAssignment.transaction_id)
        .join(RecurringMember, RecurringMember.transaction_id == Transaction.id)
        .where(
            RecurringMember.series_id.in_([link.series_id for link in contract.links])
        )
        .order_by(Transaction.booking_date.desc().nulls_last(), Transaction.id.desc())
        .limit(1)
    )


def _paying(transaction_ids: list[int]) -> sa.Select[tuple[int]]:
    """The contracts that the given transactions pay for."""
    return (
        sa.select(ContractSeries.contract_id)
        .join(RecurringMember, RecurringMember.series_id == ContractSeries.series_id)
        .where(RecurringMember.transaction_id.in_(transaction_ids))
    )


def _categorize_contracts(
    session: Session, contract_ids: sa.Select[tuple[int]], category_id: int
) -> None:
    # A contract's own category is never overwritten by a single payment.
    session.execute(
        sa.update(Contract)
        .where(Contract.id.in_(contract_ids), Contract.category_id.is_(None))
        .values(category_id=category_id)
    )


def _with_series_peers(transaction_ids: list[int]) -> sa.ColumnElement[bool]:
    """The transactions and every other payment of their series."""
    series = sa.select(RecurringMember.series_id).where(
        RecurringMember.transaction_id.in_(transaction_ids)
    )
    peers = sa.select(RecurringMember.transaction_id).where(
        RecurringMember.series_id.in_(series)
    )
    return sa.or_(Transaction.id.in_(transaction_ids), Transaction.id.in_(peers))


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
    moved_transactions, moved_rules = reassign(session, doomed, replacement.id)
    session.execute(sa.delete(Category).where(Category.parent_id == category.id))
    session.execute(sa.delete(Category).where(Category.id == category.id))
    session.flush()
    return moved_transactions, moved_rules


def reassign(
    session: Session, category_ids: Collection[int], target_id: int
) -> tuple[int, int]:
    """Give everything that has one of the categories the target instead.

    Assignments keep their source and rule, and rules their position, so the
    automatic categorization stays as it was. Returns the number of moved
    transactions and rules.
    """
    moved_transactions = session.execute(
        sa.update(CategoryAssignment)
        .where(CategoryAssignment.category_id.in_(category_ids))
        .values(category_id=target_id)
    ).rowcount
    moved_rules = session.execute(
        sa.update(Rule)
        .where(Rule.category_id.in_(category_ids))
        .values(category_id=target_id)
    ).rowcount
    # Contracts are not counted: their category only groups them.
    session.execute(
        sa.update(Contract)
        .where(Contract.category_id.in_(category_ids))
        .values(category_id=target_id)
    )
    return moved_transactions, moved_rules
