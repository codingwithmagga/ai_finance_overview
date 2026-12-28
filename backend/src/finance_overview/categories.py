"""The API of categories: two levels, a default set, editing, deletion, merging."""

from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from finance_overview.accounts import MAX_ID, DatabaseSession
from finance_overview.categorizing import move_to_replacement
from finance_overview.category_merging import (
    MergePlan,
    MergeRefused,
    Refusal,
    merge_categories,
    plan_merge,
)
from finance_overview.storage.database import fold_text
from finance_overview.storage.models import (
    MAX_CATEGORY_NAME_LENGTH,
    Category,
    CategoryAssignment,
    Rule,
)

CategoryId = Annotated[int, Path(ge=1, le=MAX_ID)]


def _printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("Control characters are not allowed")
    return value


CategoryName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=MAX_CATEGORY_NAME_LENGTH
    ),
    AfterValidator(_printable),
]


class CategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: CategoryName
    # Without a parent, the category is a top-level one.
    parent_id: Annotated[int, Field(ge=1, le=MAX_ID, strict=True)] | None = None
    needs_proof: Annotated[bool, Field(strict=True)] = False


class CategoryChange(BaseModel):
    """Only the fields that are sent change; parent_id null makes it top-level."""

    model_config = ConfigDict(extra="forbid")

    name: CategoryName | None = None
    parent_id: Annotated[int, Field(ge=1, le=MAX_ID, strict=True)] | None = None
    needs_proof: Annotated[bool, Field(strict=True)] | None = None


class CategoryMove(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Required, so that nothing moves to the top level by accident.
    parent_id: Annotated[int, Field(ge=1, le=MAX_ID, strict=True)] | None


class CategoryView(BaseModel):
    id: int
    name: str
    parent_id: int | None
    # Marked by the user; a subcategory of a marked category needs proof too.
    needs_proof: bool
    # Transactions that have it directly, not through a subcategory.
    transaction_count: int
    rule_count: int


class Replaced(BaseModel):
    moved_transactions: int
    moved_rules: int


class MergeView(BaseModel):
    transactions: int
    manual_transactions: int
    rules: int
    contracts: int
    moved_subcategories: list[str]
    joined_subcategories: list[str]
    loses_proof: bool
    token: str


class MergeData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_id: Annotated[int, Field(ge=1, le=MAX_ID, strict=True)]
    # From the preview; the merge is refused if anything changed since.
    token: Annotated[str, StringConstraints(min_length=64, max_length=64)]


router = APIRouter(prefix="/categories")


@router.get("")
def list_categories(session: DatabaseSession) -> list[CategoryView]:
    categories = session.scalars(sa.select(Category)).all()
    transactions = {
        category_id: count
        for category_id, count in session.execute(
            sa.select(CategoryAssignment.category_id, sa.func.count()).group_by(
                CategoryAssignment.category_id
            )
        )
    }
    rules = {
        category_id: count
        for category_id, count in session.execute(
            sa.select(Rule.category_id, sa.func.count()).group_by(Rule.category_id)
        )
    }
    # Parents first, each followed by its children, alphabetically.
    ordered = sorted(
        categories,
        key=lambda c: (
            fold_text(_top_of(c, categories).name),
            c.parent_id is not None,
            fold_text(c.name),
        ),
    )
    return [
        CategoryView(
            id=c.id,
            name=c.name,
            parent_id=c.parent_id,
            needs_proof=c.needs_proof,
            transaction_count=transactions.get(c.id, 0),
            rule_count=rules.get(c.id, 0),
        )
        for c in ordered
    ]


def _top_of(category: Category, categories: list[Category]) -> Category:
    if category.parent_id is None:
        return category
    return next(c for c in categories if c.id == category.parent_id)


@router.post("", status_code=201)
def create_category(data: CategoryCreate, session: DatabaseSession) -> CategoryView:
    _check_parent(session, data.parent_id)
    _check_name_free(session, data.name, data.parent_id, own_id=None)
    category = Category(
        name=data.name, parent_id=data.parent_id, needs_proof=data.needs_proof
    )
    session.add(category)
    session.commit()
    return _view(session, category)


@router.patch("/{category_id}")
def change_category(
    category_id: CategoryId, data: CategoryChange, session: DatabaseSession
) -> CategoryView:
    category = _existing(session, category_id)
    name = data.name if data.name is not None else category.name
    parent_id = (
        data.parent_id if "parent_id" in data.model_fields_set else category.parent_id
    )
    if parent_id != category.parent_id:
        _check_parent(session, parent_id, own_id=category.id)
    _check_name_free(session, name, parent_id, own_id=category.id)
    category.name = name
    category.parent_id = parent_id
    if data.needs_proof is not None:
        category.needs_proof = data.needs_proof
    session.commit()
    return _view(session, category)


@router.post("/{category_id}/move")
def move_category(
    category_id: CategoryId, data: CategoryMove, session: DatabaseSession
) -> CategoryView:
    """Moves a category; below a parent, its subcategories end up beside it."""
    category = _existing(session, category_id)
    if data.parent_id != category.parent_id:
        _check_is_parent(session, data.parent_id, own_id=category.id)
        # There are only two levels, so the subcategories cannot stay below it.
        moved = [category, *_children(session, category.id)]
        names = [fold_text(c.name) for c in moved]
        if len(set(names)) < len(names):
            raise HTTPException(409, "category_name_taken")
        for each in moved:
            _check_name_free(session, each.name, data.parent_id, own_id=each.id)
        for each in moved:
            each.parent_id = data.parent_id
        session.commit()
    return _view(session, category)


@router.delete("/{category_id}")
def delete_category(
    category_id: CategoryId,
    # Required: what has the category must go somewhere.
    replacement_id: Annotated[int, Query(ge=1, le=MAX_ID)],
    session: DatabaseSession,
) -> Replaced:
    category = _existing(session, category_id)
    replacement = session.get(Category, replacement_id)
    if replacement is None or replacement.id == category.id:
        raise HTTPException(409, "invalid_replacement")
    if replacement.parent_id == category.id:
        # Its subcategories are deleted with it.
        raise HTTPException(409, "invalid_replacement")
    transactions, rules = move_to_replacement(session, category, replacement)
    session.commit()
    return Replaced(moved_transactions=transactions, moved_rules=rules)


@router.get("/{category_id}/merge")
def preview_merge(
    category_id: CategoryId,
    target_id: Annotated[int, Query(ge=1, le=MAX_ID)],
    session: DatabaseSession,
) -> MergeView:
    try:
        plan: MergePlan = plan_merge(session, category_id, target_id)
    except MergeRefused as refused:
        raise _merge_refused(refused) from None
    return MergeView.model_validate(plan, from_attributes=True)


@router.post("/{category_id}/merge")
def merge_category(
    category_id: CategoryId, data: MergeData, session: DatabaseSession
) -> Replaced:
    try:
        merged = merge_categories(session, category_id, data.target_id, data.token)
    except MergeRefused as refused:
        raise _merge_refused(refused) from None
    session.commit()
    return Replaced(
        moved_transactions=merged.moved_transactions, moved_rules=merged.moved_rules
    )


def _merge_refused(refused: MergeRefused) -> HTTPException:
    status = 404 if refused.reason is Refusal.CATEGORY_NOT_FOUND else 409
    return HTTPException(status, refused.reason.value)


def _existing(session: Session, category_id: int) -> Category:
    category = session.get(Category, category_id)
    if category is None:
        raise HTTPException(404, "category_not_found")
    return category


def _children(session: Session, category_id: int) -> list[Category]:
    return list(
        session.scalars(sa.select(Category).where(Category.parent_id == category_id))
    )


def _check_is_parent(
    session: Session, parent_id: int | None, own_id: int | None = None
) -> None:
    if parent_id is None:
        return
    parent = session.get(Category, parent_id)
    if parent is None:
        raise HTTPException(404, "category_not_found")
    if parent.parent_id is not None or parent.id == own_id:
        raise HTTPException(409, "category_too_deep")


def _check_parent(
    session: Session, parent_id: int | None, own_id: int | None = None
) -> None:
    _check_is_parent(session, parent_id, own_id)
    if parent_id is not None and own_id is not None and _children(session, own_id):
        raise HTTPException(409, "category_too_deep")


def _check_name_free(
    session: Session, name: str, parent_id: int | None, own_id: int | None
) -> None:
    siblings = session.scalars(
        sa.select(Category).where(
            Category.parent_id == parent_id
            if parent_id is not None
            else Category.parent_id.is_(None),
            Category.id != (own_id or 0),
        )
    )
    if any(fold_text(s.name) == fold_text(name) for s in siblings):
        raise HTTPException(409, "category_name_taken")


def _view(session: Session, category: Category) -> CategoryView:
    return CategoryView(
        id=category.id,
        name=category.name,
        parent_id=category.parent_id,
        needs_proof=category.needs_proof,
        transaction_count=session.scalar(
            sa.select(sa.func.count()).where(
                CategoryAssignment.category_id == category.id
            )
        )
        or 0,
        rule_count=session.scalar(
            sa.select(sa.func.count()).where(Rule.category_id == category.id)
        )
        or 0,
    )
