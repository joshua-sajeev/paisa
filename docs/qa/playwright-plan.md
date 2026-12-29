# Playwright Coverage Plan

## Goal

Extend browser coverage from current smoke journeys to the core money workflows users rely on. Keep API contract checks in pytest and Bruno; use Playwright to verify UI behavior, navigation, visible errors, and resulting page state.

## Priority 1: High-priority journeys

### Transaction creation

- Add expense through all three form steps; verify it appears with expected amount, account, and category.
- Add transfer between two accounts; verify selected source and destination and resulting transaction.
- Cover amount and required-account validation; verify invalid input blocks save and displays an error.
- Verify cancel and back actions preserve or discard form state as designed.

### Transaction editing and deletion

- Open an existing transaction, change amount and name, save, and verify updated list details.
- Open delete confirmation, cancel, and verify transaction remains.
- Confirm deletion and verify transaction disappears from list and dashboard activity.

### Account lifecycle

- Edit account name and icon; verify updated account card and statement heading.
- Archive an account; verify it leaves active accounts and appears under archived accounts.
- Restore archived account; verify it returns to active accounts.
- Change primary account; verify primary marker moves to selected account.
- Open account statement and verify account-specific transactions and navigation.

### Transaction filters

- Filter by type, category, account, and jar; verify only matching transactions remain.
- Filter by date range and minimum/maximum amount; verify boundary results.
- Combine filters, reset them, and verify full results return.
- Verify search still composes correctly with advanced filters.

### Pagination

- Create enough transactions to require multiple pages.
- Navigate forward and backward; verify distinct results and correct page state.
- Apply a filter while on a later page; verify results do not remain stranded on an empty page.

## Priority 2: Next journeys

### Templates

- Create, edit, and delete a template; verify each action in the list.
- Launch expense, income, and transfer templates; verify type, name, category, and configured accounts populate correctly.
- Complete a template-started transaction and verify it appears in transactions.

### Jars and allocations

- Create and edit a jar; verify details in the jar list.
- Update allocations and verify allocation summary/history reflects changes.
- Apply allocation-history date range and verify displayed entries match range.

### Authentication session

- Enter valid PIN and verify dashboard navigation.
- Log out and verify protected routes redirect to login.
- Expire or invalidate session in test setup and verify protected route redirects cleanly.

### Dashboard privacy

- Toggle balance privacy on and verify monetary values are hidden.
- Toggle privacy off and verify values return.

### Responsive layout

- Run login, account creation, transaction creation, and filtering at desktop viewport.
- Keep current 390×844 mobile viewport coverage for those journeys.
- Verify primary actions and filter controls remain visible and usable at both sizes.
- At desktop width, verify dashboard summary, accounts, jars, and recent activity render without overlap.

## Suggested implementation order

1. Extract reusable login and entity setup helpers; ensure each test owns its records.
2. Add expense and transfer creation plus validation cases.
3. Add edit/delete and account lifecycle coverage.
4. Add filters and pagination coverage with deterministic transaction fixtures.
5. Add templates, jars, session, privacy, and desktop viewport cases.

## Acceptance criteria

- Each test asserts a user-visible result, not only a successful click or response.
- Tests avoid relying on execution order or data left by another test.
- Test records use unique names and isolated disposable database configured by [Playwright Browser QA](playwright.md).
- Destructive actions include both cancel and confirm behavior where the UI offers confirmation.
- Filter tests cover single filters, combined filters, and reset behavior.
- No test targets shared or hosted financial data.

## Current baseline

Current suite covers invalid PIN, protected-route redirect, account creation and duplicate rejection, income creation, and transaction search. Track additions in [critical-journeys.spec.ts](../../frontend/e2e/critical-journeys.spec.ts).
