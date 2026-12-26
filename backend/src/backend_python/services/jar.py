from calendar import monthrange
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend_python.errors.jars import (
    DuplicateJarNameError,
    EmptyAllocationConfigurationError,
    InvalidAllocationTypeError,
    InvalidAllocationValueError,
    InvalidJarUpdateError,
    JarHasRemainingBalanceError,
    JarNameEmptyError,
    JarNotFoundError,
    MissingRemainderJarError,
    MultipleRemainderJarsError,
    PercentageAllocationExceededError,
)
from backend_python.models.jar import Jar
from backend_python.models.jar_allocation import JarAllocation
from backend_python.repositories.jar import JarRepository
from backend_python.repositories.jar_allocation import JarAllocationRepository
from backend_python.schemas.jar import (
    JarAllocationRuleItem,
    JarCreate,
    JarDetailsRead,
    JarRead,
    JarSummaryRead,
    JarUpdate,
)
from backend_python.schemas.jar_allocation import (
    AllocationHistoryRead,
    AllocationMonthlySummaryRead,
    JarAllocationHistoryItem,
)

IST = ZoneInfo("Asia/Kolkata")


class JarService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = JarRepository(db)
        self.allocation_repository = JarAllocationRepository(db)

    def create_jar(self, data: JarCreate) -> JarRead:
        name = data.name.strip()
        icon_key = data.icon_key.strip() or "jar"
        if not name:
            raise JarNameEmptyError()
        self._ensure_name_available(name)

        jars = [jar for jar in self.repository.get_all() if not jar.is_archived]
        if jars:
            if data.allocation_value is None:
                raise InvalidAllocationValueError(
                    "allocation_value is required for additional jars"
                )
            allocation_type = "percentage"
            allocation_value = data.allocation_value
        else:
            if data.allocation_value is not None:
                raise InvalidAllocationValueError(
                    "allocation_value is only valid for additional jars"
                )
            allocation_type = "remainder"
            allocation_value = 0
        self._validate_rule(allocation_type, allocation_value)
        self._validate_configuration(
            [(jar.allocation_type, jar.allocation_value) for jar in jars]
            + [(allocation_type, allocation_value)]
        )
        jar = Jar(
            name=name,
            icon_key=icon_key,
            allocation_type=allocation_type,
            allocation_value=allocation_value,
            rollover=data.rollover,
        )
        self.repository.add(jar)
        self._commit(jar)
        return JarRead.model_validate(jar)

    def list_jars(
        self,
        start: datetime,
        end: datetime,
    ) -> list[JarSummaryRead]:
        responses = []
        for jar in self.repository.get_all():
            allocated = self.allocation_repository.sum_allocated(jar.id, start, end)
            used = self.allocation_repository.sum_used(jar.id, start, end)
            carry_in = 0
            if jar.rollover:
                carry_in = self.allocation_repository.sum_allocated(
                    jar.id, None, start
                ) - self.allocation_repository.sum_used(jar.id, None, start)
            available = carry_in + allocated - used
            responses.append(
                JarSummaryRead(
                    **JarRead.model_validate(jar).model_dump(),
                    carry_in=carry_in,
                    allocated_amount=allocated,
                    used_amount=used,
                    available_amount=available,
                    used_percentage=used / allocated * 100 if allocated else 0,
                    available_percentage=(
                        available / allocated * 100 if allocated else 0
                    ),
                )
            )
        return responses

    def get_details(
        self,
        jar_id: UUID,
        start: datetime,
        end: datetime,
    ) -> JarDetailsRead:
        jar = self.repository.get_by_id(jar_id)
        if jar is None:
            raise JarNotFoundError()
        summary = next(item for item in self.list_jars(start, end) if item.id == jar_id)
        return JarDetailsRead(
            id=summary.id,
            name=summary.name,
            icon_key=summary.icon_key,
            allocation_type=summary.allocation_type,
            allocation_value=summary.allocation_value,
            carry_in=summary.carry_in,
            allocated=summary.allocated_amount,
            used=summary.used_amount,
            available=summary.available_amount,
            used_percentage=summary.used_percentage,
            available_percentage=summary.available_percentage,
        )

    def update_jar(self, jar_id: UUID, data: JarUpdate) -> JarRead:
        jar = self._get_jar(jar_id)
        updates = data.model_dump(exclude_unset=True, exclude_none=True)
        if not updates:
            raise InvalidJarUpdateError("At least one field must be provided")
        if updates.get("is_archived") and not jar.is_archived:
            now = datetime.now(IST)
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(days=monthrange(now.year, now.month)[1])
            summary = next(
                item for item in self.list_jars(start, end) if item.id == jar_id
            )
            if summary.available_amount != 0:
                raise JarHasRemainingBalanceError()
        if "name" in updates:
            name = (updates["name"] or "").strip()
            if not name:
                raise JarNameEmptyError()
            will_be_archived = updates.get("is_archived", jar.is_archived)
            if not jar.is_archived and not will_be_archived:
                self._ensure_name_available(name, exclude_id=jar.id)
            jar.name = name
        if "icon_key" in updates:
            icon_key = (updates["icon_key"] or "").strip()
            if not icon_key:
                raise InvalidJarUpdateError()
            jar.icon_key = icon_key
        if "rollover" in updates:
            jar.rollover = updates["rollover"]
        if "is_archived" in updates and updates["is_archived"] != jar.is_archived:
            jar.is_archived = updates["is_archived"]
            active = [
                item
                for item in self.repository.get_all()
                if item.id != jar.id and not item.is_archived
            ]
            if not jar.is_archived:
                active.append(jar)
            self._validate_configuration(
                [(item.allocation_type, item.allocation_value) for item in active]
            )
        self._commit(jar)
        return JarRead.model_validate(jar)

    def set_remainder_jar(
        self, jar_id: UUID, allocation_value: int | None = None
    ) -> JarRead:
        jar = self._get_jar(jar_id)
        if jar.is_archived:
            raise InvalidJarUpdateError("Cannot set an archived jar as remainder")
        if jar.allocation_type == "remainder":
            return JarRead.model_validate(jar)

        if allocation_value is None:
            raise InvalidAllocationValueError(
                "allocation_value is required to set a new remainder jar"
            )
        self._validate_rule("percentage", allocation_value)

        active_jars = [
            item for item in self.repository.get_all() if not item.is_archived
        ]
        rules: list[tuple[str, int]] = []
        previous_remainder: Jar | None = None
        for active in active_jars:
            if active.id == jar.id:
                rules.append(("remainder", 0))
            elif active.allocation_type == "remainder":
                previous_remainder = active
                rules.append(("percentage", allocation_value))
            else:
                rules.append((active.allocation_type, active.allocation_value))

        if previous_remainder is None:
            raise MissingRemainderJarError()
        self._validate_configuration(rules)

        previous_remainder.allocation_type = "percentage"
        previous_remainder.allocation_value = allocation_value
        try:
            self.db.flush()
        except Exception:
            self.db.rollback()
            raise
        jar.allocation_type = "remainder"
        jar.allocation_value = 0
        self._commit(jar)
        return JarRead.model_validate(jar)

    def update_allocations(self, updates: list[JarAllocationRuleItem]) -> None:
        jars = [jar for jar in self.repository.get_all() if not jar.is_archived]
        by_id = {jar.id: jar for jar in jars}
        seen: set[UUID] = set()
        proposed = {jar.id: (jar.allocation_type, jar.allocation_value) for jar in jars}
        for update in updates:
            if update.id in seen:
                raise InvalidJarUpdateError("Duplicate jar allocation")
            seen.add(update.id)
            jar = by_id.get(update.id)
            if jar is None:
                raise JarNotFoundError()
            self._validate_rule(update.allocation_type, update.allocation_value)
            proposed[jar.id] = (update.allocation_type, update.allocation_value)
        self._validate_configuration(list(proposed.values()))
        for update in updates:
            jar = by_id[update.id]
            jar.allocation_type = update.allocation_type
            jar.allocation_value = update.allocation_value
        self._commit()

    def allocate_income(
        self,
        transaction_id: UUID,
        total_income: int,
    ) -> dict[UUID, int]:
        jars = [jar for jar in self.repository.get_all() if not jar.is_archived]
        allocations = self.calculate_income_allocations(jars, total_income)
        self.db.add_all(
            [
                JarAllocation(
                    transaction_id=transaction_id,
                    jar_id=jar.id,
                    allocation_type=jar.allocation_type,
                    amount=allocations[jar.id],
                )
                for jar in jars
                if allocations[jar.id] > 0
            ]
        )
        self.db.flush()
        return allocations

    @classmethod
    def calculate_income_allocations(
        cls, jars: list[Jar], total_income: int
    ) -> dict[UUID, int]:
        if total_income < 0:
            raise InvalidAllocationValueError()
        cls._validate_configuration(
            [(jar.allocation_type, jar.allocation_value) for jar in jars]
        )
        allocations: dict[UUID, int] = {}
        remainder: Jar | None = None
        total_allocated = 0
        for jar in jars:
            if jar.allocation_type == "percentage":
                amount = jar.allocation_value * total_income // 100
                allocations[jar.id] = amount
                total_allocated += amount
            else:
                remainder = jar
        if remainder is None:
            raise MissingRemainderJarError()
        allocations[remainder.id] = total_income - total_allocated
        return allocations

    def list_allocations(
        self,
        *,
        month: str,
        month_start: datetime,
        month_end: datetime,
        search: str | None,
        jar_id: UUID | None,
        allocation_type: str | None,
        from_date: datetime | None,
        to_date: datetime | None,
        min_amount: int | None,
        max_amount: int | None,
        limit: int,
        offset: int,
    ) -> AllocationHistoryRead:
        rows, total = self.allocation_repository.list_history(
            search=search,
            jar_id=jar_id,
            allocation_type=allocation_type,
            from_date=from_date,
            to_date=to_date,
            min_amount=min_amount,
            max_amount=max_amount,
            limit=limit,
            offset=offset,
        )
        allocations = [
            JarAllocationHistoryItem(
                id=allocation.id,
                transaction_id=allocation.transaction_id,
                jar_id=allocation.jar_id,
                allocation_type=allocation_type,
                amount=allocation.amount,
                created_at=allocation.created_at,
                transaction_name=transaction_name,
                occurred_at=occurred_at,
                jar_name=jar_name,
            )
            for allocation, transaction_name, jar_name, occurred_at, allocation_type in rows
        ]
        total_allocated = self.allocation_repository.sum_history(month_start, month_end)
        jar_total_allocated = (
            self.allocation_repository.sum_history(
                month_start, month_end, jar_id=jar_id
            )
            if jar_id is not None
            else None
        )
        return AllocationHistoryRead(
            allocations=allocations,
            total=total,
            limit=limit,
            offset=offset,
            monthly_summary=AllocationMonthlySummaryRead(
                month=month,
                total_allocated=total_allocated,
                jar_total_allocated=jar_total_allocated,
            ),
        )

    def _get_jar(self, jar_id: UUID) -> Jar:
        jar = self.repository.get_by_id(jar_id)
        if jar is None:
            raise JarNotFoundError()
        return jar

    def _ensure_name_available(self, name: str, exclude_id: UUID | None = None) -> None:
        if self.repository.get_by_name(name, exclude_id=exclude_id) is not None:
            raise DuplicateJarNameError()

    @staticmethod
    def _validate_rule(allocation_type: str, value: int) -> None:
        if allocation_type not in {"percentage", "remainder"}:
            raise InvalidAllocationTypeError()
        if allocation_type == "percentage" and not 1 <= value <= 99:
            raise InvalidAllocationValueError()
        if allocation_type == "remainder" and value != 0:
            raise InvalidAllocationValueError()

    @staticmethod
    def _validate_configuration(rules: list[tuple[str, int]]) -> None:
        if not rules:
            raise EmptyAllocationConfigurationError()
        remainder_count = sum(kind == "remainder" for kind, _ in rules)
        percentage_sum = sum(value for kind, value in rules if kind == "percentage")
        if remainder_count == 0:
            raise MissingRemainderJarError()
        if remainder_count > 1:
            raise MultipleRemainderJarsError()
        if percentage_sum >= 100:
            raise PercentageAllocationExceededError()

    def _commit(self, jar: Jar | None = None) -> None:
        try:
            self.db.commit()
            if jar is not None:
                self.db.refresh(jar)
        except IntegrityError as exc:
            self.db.rollback()
            constraint = getattr(
                getattr(exc.orig, "diag", None), "constraint_name", None
            )
            if constraint == "uq_active_jar_name":
                raise DuplicateJarNameError() from exc
            if constraint == "uq_active_remainder_jar":
                raise MultipleRemainderJarsError() from exc
            raise
        except Exception:
            self.db.rollback()
            raise
