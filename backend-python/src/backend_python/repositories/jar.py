from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from backend_python.models.jar import Jar


class JarRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, jar_id: UUID) -> Jar | None:
        return self.db.get(Jar, jar_id)

    def get_all(self) -> list[Jar]:
        stmt = select(Jar).order_by(
            case((Jar.allocation_type == "remainder", 0), else_=1),
            Jar.created_at.desc(),
            Jar.id.desc(),
        )
        return list(self.db.scalars(stmt).all())

    def get_by_name(self, name: str, exclude_id: UUID | None = None) -> Jar | None:
        stmt = select(Jar).where(
            func.lower(func.trim(Jar.name)) == name.strip().lower(),
            Jar.is_archived.is_(False),
        )
        if exclude_id is not None:
            stmt = stmt.where(Jar.id != exclude_id)
        return self.db.scalar(stmt)

    def add(self, jar: Jar) -> Jar:
        self.db.add(jar)
        return jar
