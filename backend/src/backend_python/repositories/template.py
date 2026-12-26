from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend_python.models.template import Template


class TemplateRepository:
    def __init__(self, db: Session):
        self.db = db

    def list(self, include_archived: bool = False) -> list[Template]:
        stmt = select(Template)
        if not include_archived:
            stmt = stmt.where(Template.is_archived.is_(False))
        stmt = stmt.order_by(Template.created_at.desc())
        return list(self.db.scalars(stmt).all())

    def get_by_id(self, template_id: UUID) -> Template | None:
        return self.db.get(Template, template_id)

    def exists_active_by_name(
        self, name: str, exclude_id: UUID | None = None
    ) -> bool:
        stmt = select(Template.id).where(
            Template.is_archived.is_(False),
            func.lower(func.trim(Template.name)) == name.strip().lower(),
        )
        if exclude_id is not None:
            stmt = stmt.where(Template.id != exclude_id)
        return self.db.scalar(stmt) is not None

    def create(self, template: Template) -> Template:
        self.db.add(template)
        self.db.flush()
        self.db.refresh(template)
        return template

    def save(self, template: Template) -> Template:
        self.db.add(template)
        self.db.flush()
        self.db.refresh(template)
        return template

    def delete(self, template: Template) -> None:
        self.db.delete(template)
        self.db.flush()
