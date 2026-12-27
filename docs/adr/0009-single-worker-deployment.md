# ADR-0009: Single-Worker Deployment on Render

- Status: Accepted
- Date: 2026-12-27
- Confidence: High

## Context

Paisa is a single-user app deployed on Render as a single web service instance. `InMemorySessionStore` (`backend/src/backend/db/session_store.py`) and `LoginRateLimiter` (`backend/src/backend/middleware/rate_limiter.py`) keep session and rate-limit state in process memory. Running multiple `uvicorn` worker processes on Render would split that state across workers, causing random logouts and inconsistent rate limiting.

## Decision

Run a single backend worker process:

- `uvicorn.run` in `backend/src/backend/main.py` sets `workers=1`.
- Render's start command passes `--workers 1` to `uvicorn`.

## Consequences

- No external session or rate-limit store (such as Redis) is needed for single-user Render deployment.
- Revisit only if Paisa moves to multi-worker or multi-instance hosting, which requires moving `InMemorySessionStore` and `LoginRateLimiter` to a shared store (PostgreSQL or Redis).
