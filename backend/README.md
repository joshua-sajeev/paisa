# Paisa Backend (Python)

FastAPI + SQLAlchemy + Alembic backend for Paisa.

## Setup & Run

1. Set `DB_USER`, `DB_PASSWORD`, and `DB_NAME` (e.g. via `.env` in repo root). `DB_HOST`, `DB_PORT`, and `DB_SSLMODE` are optional.
2. Install dependencies, run migrations, and start the API:

```sh
uv sync
uv run alembic upgrade head
uv run backend-python
```

## Tests

```sh
uv run pytest
```

Run lint and coverage with the same commands used in CI:

```sh
uv run ruff check .
uv run pytest --cov=backend --cov-report=term-missing --tb=short
```

## Notes

- Account listings exclude archived accounts by default; pass `?include_archived=true` to include them.
- The first active jar is created as the remainder without an `allocation_value`. Creating additional jars requires `allocation_value` from 1 to 99, which sets their percentage. To make another jar the remainder, call `POST /api/v1/jars/{jar_id}/remainder` with the `allocation_value` percentage to assign to the previous remainder.
- Negative account balances are rejected. Expenses and transfers that would exceed an account balance return `400` with `ERR_INSUFFICIENT_BALANCE`.
- Negative jar carry is preserved across months, including jars whose rollover setting is disabled. A disabled rollover clears positive carry only.
