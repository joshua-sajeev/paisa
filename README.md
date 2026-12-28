# Paisa

Paisa is a personal finance tracker built with Python (FastAPI), Next.js, and PostgreSQL.

## Architecture

The primary backend in `backend/` uses a layered architecture (`routers`, `services`, `repositories`, `models`, `schemas`) with SQLAlchemy and Alembic for migrations. See [ADR-0001](docs/adr/0001-use-hexagonal-architecture.md) for architectural background.

The legacy Go backend is preserved in `backend-go/`.

## Core Concepts

- **Accounts**: Track personal bank accounts, cards, or cash.
- **Jars**: Budgeting pools with customized allocation types and values (e.g., envelope system).
- **Goals**: Target savings goals with deadlines and automated contributions.
- **Transactions & Templates**: Record movement of money between accounts, assign them to Jars, track master income, and define templates for repeated patterns.
- **Balance safeguards**: Transactions cannot reduce an account below zero. Jar summaries carry negative prior net balances; disabled rollover resets positive carry but preserves negative carry for the next month.

## Tech Stack

- **Backend**: Python 3.12+, FastAPI, SQLAlchemy, Alembic (`uv`)
- **Frontend**: Next.js, React, Tailwind CSS
- **Database**: PostgreSQL 18
- **Infra**: Docker & Docker Compose

## Getting Started

### Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Node.js and npm (for frontend)
- Docker and Docker Compose

### Setup

1. Configure environment variables:

```sh
cp .env.example .env
```

2. Start PostgreSQL:

```sh
docker compose up -d
```

3. Run database migrations and start the backend:

```sh
cd backend
uv sync
uv run alembic upgrade head
uv run backend-python
```

4. Start the frontend:

```sh
cd frontend
npm ci
npm run dev
```

## Tests

Run backend lint and tests from `backend/`:

```sh
cd backend
uv run ruff check .
uv run pytest --cov=backend --cov-report=term-missing --tb=short
```

The Bruno full-flow suite lives in `backend/bruno/full_flow/`. It uses a disposable database and must not run against shared or hosted demo data. See [the suite README](backend/bruno/full_flow/README.md) before running it.

## Render Deployment

The Render web service builds the frontend and backend from the repository root. Configure its build command as:

```sh
cd frontend && npm ci && npm run build && cd ../backend && uv sync --frozen
```

`npm ci` installs the frontend dependencies from `frontend/package-lock.json` before the Next.js build. When using a custom Render build command, include this install step; otherwise `next build` can fail with `next: not found`.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
