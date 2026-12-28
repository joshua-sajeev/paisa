# QA Automation Plan (`qa/automation-suite`)

## Goal Description
Raise backend test coverage from the current **74%** baseline (**151 passing tests**, 582 missed statements out of 2,208) to **>=83%** on a dedicated branch (`qa/automation-suite`), and enforce a **>=80% coverage gate** in GitHub Actions CI.

This builds directly on the existing FastAPI `TestClient` + mocked session pattern in [test_auth_integration.py](../../backend/tests/integration/test_auth_integration.py) so every new test runs in milliseconds without requiring a live PostgreSQL container in Phase 1.

## Current Coverage Baseline
| Module | Stmts | Miss | Cover | Priority |
| --- | ---: | ---: | ---: | --- |
| `src/backend/routers/transaction.py` | 134 | 98 | 27% | **Phase 1 (High ROI)** |
| `src/backend/routers/jar.py` | 96 | 58 | 40% | **Phase 1 (High ROI)** |
| `src/backend/routers/dashboard.py` | 35 | 20 | 43% | **Phase 1 (High ROI)** |
| `src/backend/routers/account.py` | 39 | 12 | 69% | **Phase 1 (High ROI)** |
| `src/backend/routers/template.py` | 27 | 6 | 78% | **Phase 1 (Quick win)** |
| `src/backend/routers/demo.py` | 15 | 6 | 60% | **Phase 1 (Quick win)** |
| `src/backend/repositories/transaction.py` | 149 | 120 | 19% | Phase 1b (Optional, DB-backed) |
| `src/backend/repositories/jar_allocation.py` | 58 | 42 | 28% | Phase 1b (Optional, DB-backed) |
| `src/backend/main.py` | 188 | 110 | 41% | Phase 1b (Error handlers/wiring) |
| **TOTAL** | **2,208** | **582** | **74%** | **Target: >=83% (Phase 1)** |

Covering the 6 router files above (~190–200 missed statements) pushes total coverage from **74% to ~83%**, comfortably above an **80%** CI gate.

## User Review Required

> [!IMPORTANT]
> **Branch & Cleanliness**
> Before starting Phase 1 implementation, create branch `qa/automation-suite` from `main`. Note that `backend/.coverage` was modified during read-only inspection and should be ignored or restored before branching.

> [!NOTE]
> **Resume Impact**
> Completing Phase 1 lets you honestly upgrade your QA resume bullet from *"74% coverage / 151 tests"* to *"83%+ coverage / ~210+ tests with CI-enforced 80% gate"*.

## Open Questions

> [!WARNING]
> **Phase 1b Scope**: Stop after Phase 1 (fast, no-DB router tests hitting ~83% + CI gate), or also include Phase 1b (repository tests against a test PostgreSQL/SQLite DB)?

---

## Proposed Changes

### Phase 1: Branch Setup & Shared Integration Fixture

#### [NEW] `backend/tests/integration/conftest.py`
Create a shared fixture module (matching `test_auth_integration.py`) so router tests do not duplicate auth/session boilerplate:
- `isolate_state` (`autouse=True`): clears `session_store` and `rate_limiter`, sets `DEMO_MODE=False`, clears `app.dependency_overrides` on teardown.
- `mock_session`: `MagicMock()` wired into `app.dependency_overrides[get_session]`.
- `authed_client`: `TestClient(app)` with a valid session cookie pre-attached.

```python
@pytest.fixture
def authed_client(mock_session: MagicMock) -> TestClient:
    app.dependency_overrides[get_session] = lambda: mock_session
    session = session_store.create()
    client = TestClient(app)
    client.cookies.set("session_id", session.id)
    return client
```

---

### Phase 1: Router & Filter Integration Tests (No DB Required)

#### [NEW] `backend/tests/integration/test_transaction_router.py`
Targets **~98 missed statements** in `src/backend/routers/transaction.py`.
What to write:
1. **Helper/parser boundary tests**:
   - `_parse_time`: ISO date (`YYYY-MM-DD`) lower/upper bound IST->UTC conversion, tz-aware ISO datetime, naive datetime (returns `None`), invalid string (returns `None`).
   - `_optional_uuid`: empty, valid UUID, malformed UUID.
   - `_optional_int`: `None`, valid int, malformed int.
2. **Global transaction list filters (`GET /api/v1/transactions`)**:
   - Defaults (`limit=20`, `offset=0`), clamping (`limit<=0` -> `20`, `limit>100` -> `100`, non-int `limit`/`offset`, negative `offset` -> `0`).
   - Valid vs invalid `type` and `category` pass-through.
   - `account_id` vs `account` alias, `jar_id`, `search`, `min_amount`, `max_amount`, `from_date`, `to_date`.
3. **Statement filters (`GET /api/v1/accounts/{account_id}/statement`)**:
   - Valid filter forwarding (cursor, type, category, jar_id, jar_name, search, dates, amount bounds).
   - `400 BAD_REQUEST` error codes: `INVALID_LIMIT` (non-int, `0`, `101`), invalid `cursor` UUID, invalid `jar_id` UUID, invalid `type`, invalid `category`, invalid `min_amount`/`max_amount`, invalid date strings.
4. **CRUD route wiring**:
   - `POST /api/v1/transactions` -> `201`
   - `GET /api/v1/transactions/{id}` -> `200`
   - `PATCH /api/v1/transactions/{id}` -> `200`
   - `DELETE /api/v1/transactions/{id}` -> `204`

#### [NEW] `backend/tests/integration/test_jar_router.py`
Targets **~58 missed statements** in `src/backend/routers/jar.py`.
What to write:
1. **Date/month validation helpers**:
   - `_date`: valid `YYYY-MM-DD`, bad format (`2026-1-1`, `not-a-date`) -> `InvalidDateRangeError`.
   - `_range`: only `start_date` or only `end_date` -> error; `end < start` -> error; range `>= 366` days -> error; default (`None, None`) returns current IST month.
   - `_month_range`: valid `YYYY-MM`, December rollover to Jan next year, invalid format -> `InvalidMonthError`.
2. **Route wiring**:
   - `POST /api/v1/jars` (`201`), `GET /api/v1/jars`, `GET /api/v1/jars/{id}/details`, `PATCH /api/v1/jars/allocations` (empty list -> `InvalidJarUpdateError`, valid -> `200`), `PATCH /api/v1/jars/{id}`, `POST /archive`, `POST /unarchive`, `POST /remainder`, `GET /api/v1/allocations`.

#### [NEW] `backend/tests/integration/test_dashboard_router.py`
Targets **~20 missed statements** in `src/backend/routers/dashboard.py`.
What to write:
1. `_current_month_range`: normal month and December->January rollover.
2. `GET /api/v1/dashboard` with active accounts, jars, income/expense transactions -> asserts `total_balance`, `monthly_income`, `monthly_expense`, `monthly_savings`, `monthly_savings_rate`, `recent_transactions`, and `jars` payload fields.
3. Zero-income edge case -> `monthly_savings_rate == 0.0` (no division by zero).

#### [NEW] `backend/tests/integration/test_account_router.py`
Targets **~12 missed statements** in `src/backend/routers/account.py`.
What to write:
- `POST /api/v1/accounts` (`201`), `GET /api/v1/accounts?include_archived=true`, `PATCH /api/v1/accounts/{id}`, `DELETE /api/v1/accounts/{id}` (`204`), `POST /primary`, `POST /archive`, `POST /unarchive`.

#### [NEW] `backend/tests/integration/test_template_and_demo_routers.py`
Targets **~12 missed statements** in `src/backend/routers/template.py` and `src/backend/routers/demo.py`.
What to write:
- Templates: `GET`, `POST` (`201`), `PATCH`, `POST /archive`, `POST /unarchive`, `DELETE` (`204`).
- Demo: `GET /api/v1/demo/mode`, `POST /api/v1/demo/reset` (both `DEMO_MODE=False` guard and `DEMO_MODE=True` path).

---

### Phase 1: Enforce Coverage Gate in CI

#### [MODIFY] `.github/workflows/ci.yml`
Add `--cov-fail-under=80` to the pytest step so future PRs cannot drop coverage below 80%:

```diff
       - name: Run pytest with coverage
-        run: uv run pytest --cov=backend --cov-report=term-missing --tb=short
+        run: uv run pytest --cov=backend --cov-report=term-missing --cov-fail-under=80 --tb=short
```

---

### Execution Sequence (Recommended Roadmap)

```mermaid
flowchart LR
    A["Phase 1: Router tests + CI 80% gate"] --> B["Phase 1b (optional): Repo/DB tests"]
    B --> C["Phase 2 (later): Bruno 87-step flow in CI"]
    C --> D["Phase 3 (later): Playwright E2E smoke tests"]
```

- **Phase 2 (Future)**: Add a `bruno-e2e` job in `.github/workflows/ci.yml` with a PostgreSQL 16 service container, run `alembic upgrade head`, start `uvicorn`, and execute `bru run full_flow --env local`.
- **Phase 3 (Future)**: Add Playwright in `frontend/` for critical UI flows (PIN login, create transaction, verify dashboard balance update).

---

## Verification Plan

### Automated Tests
Run from `backend/`:
```bash
uv run ruff check .
uv run pytest --cov=backend --cov-report=term-missing --cov-fail-under=80 --tb=short
```
Expected outcome:
- Ruff exits `0` with no lint errors.
- All existing 151 tests + new router integration tests pass.
- Total coverage prints **>=80%** (target ~83%) and exits `0`.

### Manual Verification
1. Verify git branch is `qa/automation-suite` (not `main`) before committing.
2. Confirm GitHub Actions `Backend Lint & Tests` check passes on the PR and enforces `--cov-fail-under=80`.
3. Update your resume LaTeX entry with the exact final test count and coverage % printed by `pytest --cov`.
