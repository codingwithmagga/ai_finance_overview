"""Merge one category into another, after a preview of what moves.

The target stays as it is; the source goes. Subcategories of the source move
under the target, and one whose name the target already has joins that
subcategory. Everything that had a removed category gets its replacement, so
manual decisions stay manual and rules keep their place.
"""

import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum

import sqlalchemy as sa
from sqlalchemy.orm import Session

from finance_overview.categorizing import reassign
from finance_overview.storage.database import fold_text
from finance_overview.storage.models import (
    AssignmentSource,
    Category,
    CategoryAssignment,
    Contract,
    Rule,
)


class Refusal(StrEnum):
    CATEGORY_NOT_FOUND = "category_not_found"
    INVALID_MERGE_TARGET = "invalid_merge_target"
    # Subcategories cannot go below a subcategory: only two levels exist.
    CATEGORY_TOO_DEEP = "category_too_deep"
    CATEGORY_CHANGED = "category_changed"


class MergeRefused(Exception):
    def __init__(self, reason: Refusal) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class MergePlan:
    # Counted over the source and its subcategories.
    transactions: int
    manual_transactions: int
    rules: int
    contracts: int
    # Names of the subcategories that move under the target as they are.
    moved_subcategories: list[str]
    # Names of the subcategories that join one of the target's.
    joined_subcategories: list[str]
    # Whether a category that needs proof now ends up in one that does not.
    loses_proof: bool
    # Changes whenever any of the above or a category involved changes.
    token: str


@dataclass(frozen=True)
class Merged:
    moved_transactions: int
    moved_rules: int


@dataclass(frozen=True)
class _Moves:
    """Where each removed category goes; moved subcategories stay themselves."""

    # The target's subcategory that each joining subcategory goes to, by id.
    joined: dict[int, Category]
    moved: list[Category]


def plan_merge(session: Session, source_id: int, target_id: int) -> MergePlan:
    """What merging the source into the target would change."""
    source, target = _checked(session, source_id, target_id)
    children = _children(session, source.id)
    moves = _moves(session, target, children)
    involved = [source.id, *(child.id for child in children)]
    assignments = session.execute(
        sa.select(
            CategoryAssignment.transaction_id,
            CategoryAssignment.category_id,
            CategoryAssignment.source,
            CategoryAssignment.rule_id,
        )
        .where(CategoryAssignment.category_id.in_(involved))
        .order_by(CategoryAssignment.transaction_id)
    ).all()
    rules = session.execute(
        sa.select(Rule.id, Rule.category_id)
        .where(Rule.category_id.in_(involved))
        .order_by(Rule.id)
    ).all()
    contracts = session.scalars(
        sa.select(Contract.id)
        .where(Contract.category_id.in_(involved))
        .order_by(Contract.id)
    ).all()
    by_id = {child.id: child for child in children}
    counts = {
        "transactions": len(assignments),
        "manual_transactions": sum(
            1 for row in assignments if row.source == AssignmentSource.MANUAL
        ),
        "rules": len(rules),
        "contracts": len(contracts),
        "moved_subcategories": _names(moves.moved),
        "joined_subcategories": _names([by_id[i] for i in moves.joined]),
        "loses_proof": _loses_proof(session, source, target, children, moves),
    }
    state = [
        [_described(c) for c in (source, target, *_children(session, target.id))],
        [_described(c) for c in children],
        [list(row) for row in assignments],
        [list(row) for row in rules],
        list(contracts),
    ]
    return MergePlan(**counts, token=_token(state, counts))


def merge_categories(
    session: Session, source_id: int, target_id: int, token: str
) -> Merged:
    """Merge the source into the target, if nothing changed since the plan."""
    # Takes the write lock first, so that the plan cannot change underneath.
    session.execute(
        sa.update(Category).where(Category.id == source_id).values(name=Category.name)
    )
    if plan_merge(session, source_id, target_id).token != token:
        raise MergeRefused(Refusal.CATEGORY_CHANGED)
    source, target = _checked(session, source_id, target_id)
    children = _children(session, source.id)
    moves = _moves(session, target, children)
    transactions, rules = reassign(session, [source.id], target.id)
    for child_id, joined in moves.joined.items():
        moved_transactions, moved_rules = reassign(session, [child_id], joined.id)
        transactions += moved_transactions
        rules += moved_rules
    for child in moves.moved:
        child.parent_id = target.id
    session.flush()
    gone = [source.id, *moves.joined]
    session.execute(sa.delete(Category).where(Category.id.in_(gone)))
    session.flush()
    return Merged(moved_transactions=transactions, moved_rules=rules)


def _checked(
    session: Session, source_id: int, target_id: int
) -> tuple[Category, Category]:
    source = session.get(Category, source_id)
    target = session.get(Category, target_id)
    if source is None or target is None:
        raise MergeRefused(Refusal.CATEGORY_NOT_FOUND)
    if target.id == source.id or target.parent_id == source.id:
        raise MergeRefused(Refusal.INVALID_MERGE_TARGET)
    if target.parent_id is not None and _children(session, source.id):
        raise MergeRefused(Refusal.CATEGORY_TOO_DEEP)
    return source, target


def _children(session: Session, category_id: int) -> list[Category]:
    return list(
        session.scalars(
            sa.select(Category)
            .where(Category.parent_id == category_id)
            .order_by(Category.id)
        )
    )


def _moves(session: Session, target: Category, children: list[Category]) -> _Moves:
    existing = {fold_text(c.name): c for c in _children(session, target.id)}
    joined = {
        child.id: existing[fold_text(child.name)]
        for child in children
        if fold_text(child.name) in existing
    }
    moved = [child for child in children if child.id not in joined]
    return _Moves(joined=joined, moved=moved)


def _loses_proof(
    session: Session,
    source: Category,
    target: Category,
    children: list[Category],
    moves: _Moves,
) -> bool:
    """Whether any removed or moved category needed proof and its place does not."""

    def needs(category: Category, parent: Category | None) -> bool:
        return category.needs_proof or (parent is not None and parent.needs_proof)

    def parent_of(category: Category) -> Category | None:
        if category.parent_id is None:
            return None
        return session.get(Category, category.parent_id)

    target_needs = needs(target, parent_of(target))
    before_after = [(needs(source, parent_of(source)), target_needs)]
    for child in children:
        before = needs(child, source)
        place = moves.joined.get(child.id, child)
        before_after.append((before, needs(place, target)))
    return any(before and not after for before, after in before_after)


def _names(categories: list[Category]) -> list[str]:
    return sorted((c.name for c in categories), key=lambda name: fold_text(name) or "")


def _described(category: Category) -> list[object]:
    return [category.id, category.name, category.parent_id, category.needs_proof]


def _token(state: list[object], counts: dict[str, object]) -> str:
    described = json.dumps([state, counts], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(described.encode()).hexdigest()
