# Paisa Browser QA: Interview Project Walkthrough

This document explains the Playwright QA work in Paisa. Use it to describe the problem, implementation, test strategy, CI flow, and current limits in an interview.

## Short project pitch

> I added browser-level QA to Paisa, a personal finance app built with Next.js, FastAPI, and PostgreSQL. Existing pytest and Bruno suites already covered backend behavior and API flows, but they did not exercise the actual browser UI. I added Playwright journeys for PIN rejection, protected-page access, account creation, and transaction creation. The CI job builds the static frontend, runs it through FastAPI, and uses an isolated PostgreSQL database.

Keep the statement about CI accurate: the workflow is configured, but describe it as a passing gate only after a GitHub Actions run succeeds.

## Problem and goal

The project had three useful QA layers before this change:

- Backend unit and integration tests used pytest.
- Bruno ran a broad API flow against a disposable database.
- GitHub Actions ran backend lint, migrations, and pytest coverage checks.

Those layers did not validate user-visible behavior in a real browser. They could not catch issues involving the PIN keypad, route redirects, static page routing, browser cookies, or the multi-step transaction form.

The goal was to add a small, repeatable browser suite for high-value user journeys and run it on every pull request and push to `main`.

## What changed

### Playwright dependency and commands

`frontend/package.json` and `frontend/package-lock.json` add `@playwright/test` and two commands:

- `npm run test:e2e` runs the suite.
- `npm run test:e2e:ui` opens Playwright UI mode for interactive debugging.

The lockfile pins the resolved dependency graph so local installs and CI use the same package versions.

### Browser configuration

`frontend/playwright.config.ts` configures Chromium, the `frontend/e2e` test folder, a single worker in CI, one CI retry, and diagnostic capture.

The app is served at `http://127.0.0.1:8000`. Playwright starts the backend with `uv run backend-python`; FastAPI serves the frontend’s static export from `frontend/out` and the API from the same origin.

Same-origin testing matters here. The login page posts to `/auth/login`, while other frontend requests use `/api/v1`. Running the built frontend through FastAPI exercises the production-style routing and cookie behavior without adding a test-only proxy.

### Browser journeys

`frontend/e2e/critical-journeys.spec.ts` covers five paths:

1. Enter an incorrect PIN and confirm the UI shows the invalid-PIN message.
2. Open a protected account route while logged out, confirm redirect to login, log in, create an account, and confirm it appears.
3. Try creating a duplicate account and confirm the UI displays the server error.
4. Log in, create an account, complete the three-step income form, and confirm the saved transaction appears.
5. Create two transactions, search for one, and confirm the unrelated result disappears.

The transaction journey exercises the keypad, account selection, form progression, API submission, and resulting transaction view. It tests app behavior end to end instead of replacing backend responses with browser mocks.

Test records are created in the configured database. Local runs must use a disposable database and must not point at shared or hosted data.

### Continuous integration

The `browser-qa` job in `.github/workflows/ci.yml`:

1. Starts a separate PostgreSQL 18 service database named `paisa_e2e`.
2. Installs Python and backend dependencies, creates a test PIN hash, and applies migrations.
3. Installs frontend dependencies and builds the static export.
4. Installs Chromium and runs Playwright.
5. Uploads the HTML report, screenshots, and traces when the job fails.

The test PIN is generated at runtime for `123456`; it is not a production credential. CI disables the secure-cookie flag for local HTTP and raises the test rate-limit thresholds to avoid retry collisions.

### CodePen workflow

CodePen is a disposable place to explore an isolated visual or interaction idea. It is not part of Paisa runtime or automated testing. Once a prototype is approved, rebuild it in the frontend, then cover the user behavior with Playwright.

Do not enter real financial information into public prototypes.

## Design choices and tradeoffs

### Why Playwright

Playwright drives a real browser and can verify navigation, accessible controls, client-side state, network-backed actions, and visible results. Those are the behaviors missing from API-only checks.

### Why keep pytest and Bruno

Each test layer checks a different boundary. Pytest is suited to backend units and integration behavior. Bruno is suited to broad API sequences. Playwright is reserved for a few user journeys where browser behavior matters.

### Why run the static build through FastAPI

Paisa exports the Next.js frontend as static files and FastAPI serves those files in deployment. Using the same arrangement avoids relying on a dev server or adding test-only routing behavior.

### Why use a disposable database

The UI tests create persistent accounts and transactions. An isolated database keeps those writes away from real or shared data and gives CI a clean starting point.

## How to run locally

Follow the full setup in [playwright.md](playwright.md). Main sequence:

```sh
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

Use `npm run test:e2e:ui` to inspect or debug tests interactively. Set `E2E_PIN` if the test PIN differs from `123456`; configure `APP_PIN_HASH` with a matching hash.

## Evidence and limits to state honestly

- TypeScript validation passed when this work was checked.
- Playwright discovered five tests with `npm run test:e2e -- --list`.
- `git diff --check` passed.
- The full browser suite was not run in the development environment because it lacked the configured disposable database and built frontend.
- The production build hit a sandbox restriction while Turbopack tried to create a worker process and bind a port. This did not establish whether the build works in a normal CI runner.
- Frontend lint still reports existing issues in other frontend files. No lint issue was reported in the new Playwright files.
- CI is configured to run the suite. Do not claim the CI job passed until a real GitHub Actions run passes.

## Interview story outline

1. Explain the coverage gap: backend and API tests did not exercise browser routing or interaction.
2. Describe the smallest useful browser suite and why those journeys matter.
3. Explain how the static frontend and API share FastAPI origin in the test setup.
4. Describe isolated test data, CI setup, and failure artifacts.
5. Close with current limitations and the next useful additions: edit/delete transaction, logout/session expiry, responsive viewport coverage, and accessibility checks.
