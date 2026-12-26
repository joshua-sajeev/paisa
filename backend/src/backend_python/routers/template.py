from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend_python.db.session import get_session
from backend_python.schemas.template import TemplateCreate, TemplateRead, TemplateUpdate
from backend_python.services.template import TemplateService

SessionDep = Annotated[Session, Depends(get_session)]

template_router = APIRouter(prefix="/templates", tags=["templates"])


@template_router.get("", response_model=list[TemplateRead])
def list_templates(
    session: SessionDep,
    include_archived: bool = Query(default=False),
) -> list[TemplateRead]:
    return TemplateService(session).list(include_archived=include_archived)


@template_router.post("", response_model=TemplateRead, status_code=status.HTTP_201_CREATED)
def create_template(data: TemplateCreate, session: SessionDep) -> TemplateRead:
    return TemplateService(session).create(data)


@template_router.patch("/{template_id}", response_model=TemplateRead)
def update_template(
    template_id: UUID,
    data: TemplateUpdate,
    session: SessionDep,
) -> TemplateRead:
    return TemplateService(session).update(template_id, data)


@template_router.post("/{template_id}/archive", response_model=TemplateRead)
def archive_template(template_id: UUID, session: SessionDep) -> TemplateRead:
    return TemplateService(session).set_archived(template_id, True)


@template_router.post("/{template_id}/unarchive", response_model=TemplateRead)
def unarchive_template(template_id: UUID, session: SessionDep) -> TemplateRead:
    return TemplateService(session).set_archived(template_id, False)


@template_router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(template_id: UUID, session: SessionDep) -> None:
    TemplateService(session).delete(template_id)
