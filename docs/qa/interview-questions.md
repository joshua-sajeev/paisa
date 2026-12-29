# Paisa QA Interview Questions and Answers

Use these as practice prompts. Keep answers tied to code and evidence. Replace any bracketed result with measured CI output before giving it as a fact.

## Project and test strategy

### 1. Tell me about the QA work you added.

I added Playwright browser tests to Paisa, a Next.js and FastAPI finance tracker. The suite checks invalid PIN feedback, protected-page redirects, account creation and duplicate handling, income creation, and transaction search. I also added a CI job with an isolated PostgreSQL service and failure artifacts.

### 2. What problem did Playwright solve that pytest and Bruno did not?

Pytest and Bruno checked backend behavior and API responses. They did not click the browser keypad, verify route redirects, or walk through the transaction form. Playwright checks those user-visible paths in a real browser.

### 3. Why did you avoid moving all testing into Playwright?

Browser tests are slower and more sensitive to UI changes. I kept unit and backend integration checks in pytest, broad API flows in Bruno, and used Playwright for a small set of high-value UI journeys.

### 4. How did you choose the first browser journeys?

I chose login failure, protected-page access, account creation and duplicate handling, transaction creation, and transaction search. Those cover authentication, routing, validation, a finance workflow, and list filtering.

### 5. What is the test pyramid in this project?

Pytest provides lower-level backend unit and integration checks. Bruno covers sequential API behavior. Playwright provides a smaller browser layer for complete user journeys. Each layer checks behavior at a different boundary.

## Architecture and implementation

### 6. How does the Playwright server setup work?

Playwright starts the FastAPI app. FastAPI serves the prebuilt Next.js static files and API from port 8000. The config waits for `/health` before starting browser tests.

### 7. Why test through FastAPI instead of starting Next.js directly?

Paisa deploys the Next.js app as static files served by FastAPI. That keeps the test origin and route behavior close to deployment. It also lets the browser use same-origin session cookies for `/auth/login` and `/api/v1` calls.

### 8. How do browser tests authenticate?

They use the real login page and PIN keypad. CI generates an Argon2 hash for test PIN `123456`, and sets `COOKIE_SECURE=false` for local HTTP. That lets the browser exercise the actual session cookie flow.

### 9. How does the suite avoid rate-limit flakiness?

CI sets higher rate-limit thresholds only for the isolated test environment. That leaves the production defaults unchanged and allows retries without exhausting the test login quota.

### 10. Why are selectors based on accessible roles and labels?

Role and label selectors follow user-facing semantics and usually survive layout or CSS changes. They also make tests clearer about how a user finds and operates controls.

### 11. What does the transaction test verify?

It starts from login, creates an account, enters income in the keypad, progresses through transaction details, saves, and checks the transaction appears afterward. That verifies the browser flow and its real API integration.

### 12. What test data does the suite create?

It creates account and transaction records using the configured app API. The suite therefore requires a disposable database. CI provisions a dedicated database for this job.

## CI and diagnostics

### 13. What does the browser CI job do?

It starts PostgreSQL, installs backend dependencies, applies migrations, generates a test PIN hash, installs frontend dependencies, builds the static app, installs Chromium, and runs Playwright. On failure, it uploads reports, screenshots, and traces.

### 14. Why collect traces and screenshots only on failure?

They preserve useful context for debugging failed browser runs while avoiding unnecessary artifacts on every passing run. Playwright trace includes actions and page/network details around the failure.

### 15. When does this job run?

The workflow triggers on pull requests and pushes to `main`. I would only describe it as passing after reviewing a successful Actions run.

### 16. How do you debug a failing test locally?

Run `npm run test:e2e:ui` against a disposable database. For CI failures, download the Playwright artifact and inspect the HTML report, screenshot, and trace.

## Quality, risk, and follow-up

### 17. What are the main risks in this test suite?

The tests write persistent finance data, so they must use an isolated database. Login is rate limited, so CI config raises limits within the test job. UI text changes can also break selectors, so role and label selectors are preferred.

### 18. What did you not cover yet?

The first suite does not cover transaction edit or delete, logout, session expiry, every account or jar interaction, or broad viewport and accessibility matrices. Those are candidates for later coverage.

### 19. How would you reduce test data coupling as the suite grows?

I would add an explicit reset or fixture strategy for the dedicated test database, then keep each test isolated from records created by another test. I would also use stable, descriptive test data and clean it up when safe.

### 20. How would you add mobile coverage?

Add a mobile device project in Playwright and run the same critical journeys at a supported viewport. Then add focused assertions for mobile navigation and layout behavior where it differs.

### 21. How would you test accessibility?

Start with keyboard-only navigation and accessible names for critical controls. Add automated accessibility checks as a supplemental signal, then manually review high-impact flows because automated rules cannot catch every usability issue.

### 22. What is CodePen used for in this project?

CodePen is a disposable visual prototype space for isolated interactions. Approved ideas are rebuilt in the React app and tested there. The running app and Playwright suite do not depend on CodePen.

### 23. What evidence can you currently claim?

TypeScript passed, Playwright discovered five tests, and `git diff --check` passed. The latest local run passed two tests and exposed an ambiguous heading locator; I fixed the locator afterward. The full suite has not been rerun after that fix. The production build hit a sandbox worker-process restriction. I would report the CI result only after a real workflow run.

### 24. What would you do next?

Run the workflow in GitHub Actions and fix any real failures. Then add coverage for transaction edits and deletes, logout behavior, mobile layout, and stronger test-data isolation based on observed bugs and product priorities.

## Short technical drill

| Prompt | Key point |
|---|---|
| What does `webServer` do? | Starts backend and waits for `/health`. |
| What does `baseURL` do? | Lets tests navigate with app-relative paths. |
| Why one worker in CI? | Keeps stateful database journeys predictable. |
| Why retry once in CI? | Gives a transient test failure one retry; the suite still captures diagnostics. |
| Why not assert CSS classes? | User-facing role, label, and text behavior is more stable and meaningful. |
| Why separate E2E database? | Browser tests create durable financial records. |
| Why keep CodePen out of CI? | Prototype environment is external and not the shipped app. |
