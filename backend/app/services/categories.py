import uuid

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from app.models import Category
from app.services import audit
from app.services.errors import Conflict, NotFound


def _visible(user_id: uuid.UUID) -> ColumnElement[bool]:
    return or_(Category.user_id.is_(None), Category.user_id == user_id)


def list_categories(db: Session, user_id: uuid.UUID) -> list[Category]:
    query = select(Category).where(_visible(user_id))
    return list(db.scalars(query.order_by(Category.category_type, Category.name)))


def get_category(db: Session, user_id: uuid.UUID, category_id: uuid.UUID) -> Category:
    category = db.scalar(select(Category).where(Category.id == category_id, _visible(user_id)))
    if category is None:
        raise NotFound("Category not found")
    return category


def create_category(db: Session, user_id: uuid.UUID, name: str, category_type: str) -> Category:
    taken = db.scalar(
        select(Category.id)
        .where(func.lower(Category.name) == name.lower(), _visible(user_id))
        .limit(1)
    )
    if taken:
        raise Conflict("A category with that name already exists")
    category = Category(user_id=user_id, name=name, category_type=category_type)
    db.add(category)
    db.flush()
    audit.record(db, user_id, "category.create", "category", category.id)
    db.commit()
    db.refresh(category)
    return category
