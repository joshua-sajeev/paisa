# Playwright Browser QA

Playwright covers browser behavior that API suites cannot verify. Existing backend coverage stays in pytest and Bruno. The browser suite runs against the built frontend served by FastAPI and a disposable PostgreSQL database.

## Local run

Use a disposable local database. Browser tests create account and transaction records, so do not point them at shared or hosted data.
Build the static frontend after frontend changes; Playwright serves `frontend/out` through the backend.
Playwright starts its backend on port `8002` and sets `DB_NAME=paisa_e2e`; root `.env` stays pointed at `paisa`.

```sh
docker exec paisa-postgres psql -U paisa -d postgres -c "CREATE DATABASE paisa_e2e"

cd backend
uv sync --frozen
export DB_HOST=localhost DB_PORT=5432 DB_NAME=paisa_e2e DB_USER=paisa DB_PASSWORD=paisa
export COOKIE_SECURE=false LOGIN_RATE_BURST=30 LOGIN_RATE_PER_MINUTE=30
export APP_PIN_HASH="$(uv run python -c 'from argon2 import PasswordHasher; print(PasswordHasher().hash("123456"))')"
uv run alembic upgrade head

cd ../frontend
npm ci
npm run build
npx playwright install chromium
npm run test:e2e
```

`npm run test:e2e:ui` opens Playwright UI mode. Set `E2E_PIN` when using another test PIN; its hash must match `APP_PIN_HASH`.

## Coverage

- Reject invalid PIN through the keypad.
- Redirect unauthenticated users from protected pages.
- Log in, create an account, and verify it appears.
- Reject a duplicate account name with a visible error.
- Create income through the three-step transaction form and confirm it appears.
- Search transactions and confirm unrelated results disappear.

See the [Playwright coverage plan](playwright-plan.md) for prioritized missing journeys and acceptance criteria.

GitHub Actions runs this suite on every pull request and push to `main`. CI provisions its own PostgreSQL database, builds the frontend, and uploads traces and screenshots when a run fails.

## CodePen workflow

Use CodePen for disposable visual prototypes and isolated interactions. Keep prototypes away from real financial data. Rebuild approved UI in the Paisa frontend, then add Playwright coverage against that implementation. CodePen embeds are not part of the test environment.

For interview preparation, see the [project walkthrough](interview-project-walkthrough.md) and [practice questions](interview-questions.md).
