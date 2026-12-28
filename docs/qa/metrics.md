# QA Metrics History

Snapshot log for backend test counts, line coverage, CI gates, and notable defects caught during QA. Update this file whenever a QA milestone lands so resume metrics and engineering notes stay tied to verified commits.

## Summary

| Date | Commit | Pytest Tests | Bruno Requests | Stmts | Missed | Line Coverage | CI Gate | Notes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline (pre-`221b2be`) | see [qa-automation-plan.md](qa-automation-plan.md) | 151 | 87 | 2,208 | 582 | 74% | None | Baseline captured before router and repository test expansion |
| 2026-12-28 | `221b2be` | 172 (143 unit, 29 integration) | 87 | 2,208 | 187 | 92% | >=80% | Added router & PostgreSQL repository tests, CI gate, and fixed outflow SQL bug |

## Snapshot Details: `221b2be` (2026-12-28)

### Per-Layer Coverage

Measured from `backend/.coverage` (`uv run coverage report --show-missing`; 8 empty files skipped).

| Layer | Module | Baseline | Current | Stmts | Miss |
| --- | --- | ---: | ---: | ---: | ---: |
| **Core Services** | `services/account.py` | — | 100% | 114 | 0 |
| | `services/statement.py` | — | 100% | 20 | 0 |
| | `services/template.py` | — | 100% | 66 | 0 |
| | `services/jar.py` | — | 99% | 219 | 2 |
| | `services/transaction.py` | — | 96% | 178 | 8 |
| | `services/demo_seed.py` | — | 84% | 177 | 28 |
| **Routers** | `routers/account.py` | 69% | 100% | 39 | 0 |
| | `routers/dashboard.py` | 43% | 100% | 35 | 0 |
| | `routers/demo.py` | 60% | 100% | 15 | 0 |
| | `routers/template.py` | 78% | 100% | 27 | 0 |
| | `routers/transaction.py` | 27% | 100% | 134 | 0 |
| | `routers/jar.py` | 40% | 99% | 96 | 1 |
| | `routers/auth.py` | — | 89% | 28 | 3 |
| **Repositories** | `repositories/jar_allocation.py` | 28% | 97% | 58 | 2 |
| | `repositories/jar.py` | — | 95% | 20 | 1 |
| | `repositories/account.py` | — | 93% | 44 | 3 |
| | `repositories/transaction.py` | 19% | 83% | 149 | 25 |
| | `repositories/template.py` | — | 82% | 33 | 6 |
| **Auth / Security** | `core/security.py` | — | 100% | 15 | 0 |
| | `db/session_store.py` | — | 100% | 32 | 0 |
| | `middleware/auth.py` | — | 100% | 15 | 0 |
| | `errors/auth.py` | — | 100% | 5 | 0 |
| | `middleware/rate_limiter.py` | — | 83% | 48 | 8 |
| **App / Entrypoint** | `main.py` | 41% | 51% | 188 | 92 |
| **Models** | all models | — | 100% | 109 | 0 |
| **Schemas** | `schemas/transaction.py` | — | 98% | 102 | 2 |
| | all other schemas | — | 100% | 128 | 0 |
| **Total** | | **74%** | **92%** | **2,208** | **187** |

*Note: `—` indicates the baseline per-module percentage was not recorded in [qa-automation-plan.md](qa-automation-plan.md).*

### Defects Caught

- **Transaction outflow SQL aggregation (`221b2be`)**: In `backend/src/backend/repositories/transaction.py`, outflow summation used `in_range & ~is_inflow` instead of `in_range & (Transaction.from_account_id == account_id)`. Fixed and covered by PostgreSQL repository integration tests.

### CI Gate

Defined in `.github/workflows/ci.yml` (`backend-qa` job):
- PostgreSQL 18 service container
- `uv sync --frozen`
- `uv run ruff check .`
- `uv run alembic upgrade head`
- `uv run pytest --cov=backend --cov-report=term-missing --cov-fail-under=80 --tb=short`

## How to Refresh

From `backend/` (with PostgreSQL running and migrations applied):

```sh
uv run ruff check .
uv run pytest --cov=backend --cov-report=term-missing --cov-fail-under=80 --tb=short
uv run pytest tests/unit --collect-only -q | tail -n 1
uv run pytest tests/integration --collect-only -q | tail -n 1
```
