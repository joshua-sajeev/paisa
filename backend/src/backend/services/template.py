from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models.template import Template
from backend.repositories.template import TemplateRepository
from backend.schemas.template import TemplateCreate, TemplateRead, TemplateUpdate


class TemplateService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = TemplateRepository(db)

    def list(self, include_archived: bool = False) -> list[TemplateRead]:
        return [
            TemplateRead.model_validate(t)
            for t in self.repo.list(include_archived=include_archived)
        ]

    def create(self, data: TemplateCreate) -> TemplateRead:
        name = data.name.strip()
        if not name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Template name cannot be empty",
            )
        if data.amount is not None and data.amount <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Amount must be positive",
            )
        self._validate_accounts(data.type, data.from_account_id, data.to_account_id)
        if self.repo.exists_active_by_name(name):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Active template with this name already exists",
            )
        template = Template(
            name=name,
            type=data.type,
            category=data.category,
            from_account_id=data.from_account_id,
            to_account_id=data.to_account_id,
            jar_id=data.jar_id,
            amount=data.amount,
        )
        created = self.repo.create(template)
        self.db.commit()
        return TemplateRead.model_validate(created)

    def _validate_accounts(
        self,
        tx_type: str,
        from_account_id: UUID | None,
        to_account_id: UUID | None,
    ) -> None:
        if tx_type in ("expense", "transfer") and from_account_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Source account is required",
            )
        if tx_type in ("income", "transfer") and to_account_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Destination account is required",
            )

    def _get_or_404(self, template_id: UUID) -> Template:
        template = self.repo.get_by_id(template_id)
        if template is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Template not found",
            )
        return template

    def update(self, template_id: UUID, data: TemplateUpdate) -> TemplateRead:
        template = self._get_or_404(template_id)
        updates = data.model_dump(exclude_unset=True)
        if not updates:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No fields to update",
            )
        if "name" in updates:
            name = (updates["name"] or "").strip()
            if not name:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Template name cannot be empty",
                )
            if not template.is_archived and self.repo.exists_active_by_name(
                name, exclude_id=template.id
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Active template with this name already exists",
                )
            updates["name"] = name
        if (
            "amount" in updates
            and updates["amount"] is not None
            and updates["amount"] <= 0
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Amount must be positive",
            )
        for key, value in updates.items():
            setattr(template, key, value)
        saved = self.repo.save(template)
        self.db.commit()
        return TemplateRead.model_validate(saved)

    def set_archived(self, template_id: UUID, archived: bool) -> TemplateRead:
        template = self._get_or_404(template_id)
        if not archived and self.repo.exists_active_by_name(
            template.name, exclude_id=template.id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Active template with this name already exists",
            )
        template.is_archived = archived
        saved = self.repo.save(template)
        self.db.commit()
        return TemplateRead.model_validate(saved)

    def delete(self, template_id: UUID) -> None:
        template = self._get_or_404(template_id)
        self.repo.delete(template)
        self.db.commit()
