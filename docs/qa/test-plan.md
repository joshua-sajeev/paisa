# Paisa Test Plan

## Goal

Verify the disposable Bruno journey: authentication, account and jar setup, three months of transactions, statements, balances, jar allocation and rollover, transaction validation, transfers, edits, and next-month negative-balance offsets.

## Scope

- Included: Bruno preflight, account/jar creation, PIN login/logout, month-spanning master income and expenses, statement and balance checks, allocation rounding, transfers, transaction validation/edit/delete, insufficient funds, and rollover.
- Excluded: External bank sync, multi-currency conversion, performance/load testing.

## Test environment

- Database/setup: Fresh disposable local database; `DEMO_MODE=false`; PIN `123456`; Bruno flow requires empty accounts and jars.
- Browser/client: Bruno

## Preconditions

- Preflight confirms demo mode is off and account/jar tables are empty.
- Bruno creates `HDFC` (primary), `SBI`, and `FBI`.
- Bruno creates `Necessities` (remainder, rollover), `Giving` (10%, rollover), `Leisure` (15%, no rollover), and `Investment` (25%, rollover).

## Test data

| Item | Value | Notes |
|---|---|---|
| Account | HDFC (primary), SBI, FBI | Created by Bruno; test amounts are paise |
| Jar | Necessities, Giving (10%), Leisure (15%, no rollover), Investment (25%) | Remainder goes to Necessities |
| Master income | 250000, 200000, 100000, plus 1001 | Month-spanning income; odd amount checks remainder rounding |
| Expenses | 100000, 50000, 25000 and scenario-specific amounts | Paise; test uses account and jar balances |
| Rollover offset | -10000 prior net + 20000 next-month jar income | Each Giving and Leisure jar must show 10000 available |

### TC-FLOW-001 — Preflight and disposable fixture setup

- **Priority:** P1
- **Type:** API
- **Preconditions:** Fresh disposable local database; authenticated requests enabled.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Check `GET /demo/mode` | `enabled` is `false` | Matches expected | Pass |
| 2 | Check accounts and jars before setup | Both lists are empty; otherwise flow stops as unsafe to rerun | Matches expected | Pass |
| 3 | Create three accounts and four jars | HDFC, SBI, FBI, and jar rates/rollover flags match Preconditions | Matches expected | Pass |

## Test cases

### TC-AUTH-001 — Login and PIN verification

- **Priority:** P1
- **Type:** API/UI
- **Preconditions:** User account and PIN configured; user is logged out.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Submit wrong PIN | Login rejected | Matches expected | Pass |
| 2 | Submit correct PIN | Login succeeds; authenticated requests work | Matches expected | Pass |
| 3 | Log out, then access `/accounts` | Logout returns `204`; protected route returns `401` (`ERR_AUTH_REQUIRED`) | Matches expected | Pass |
| 4 | In an isolated run, submit more than 5 rapid login requests from one IP | Rate limited (`429`, `ERR_RATE_LIMITED`) per `LOGIN_RATE_BURST=5` / `LOGIN_RATE_PER_MINUTE=5`; not part of regular Bruno sequence | Matches expected | Pass |

**Coverage gap:** Bruno does not verify that a failed PIN leaves no session, or that an expired session is rejected. Test those separately.

### TC-FIN-001 — Income, jar allocation, and expense

- **Priority:** P1
- **Type:** API/UI
- **Preconditions:** `HDFC`, `SBI`, `FBI`, and four jars created; `Leisure` has `rollover=False`.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Add master incomes across month -2, previous month, and current month | Transactions save; account balances reflect income | Matches expected | Pass |
| 2 | Check jar summaries for each month | Carry-in, allocation, usage, and available totals match the configured percentages and remainder | Matches expected | Pass |
| 3 | Check statement and account balances | All six core transactions appear; expenses are negative in statement; account balances reconcile | Matches expected | Pass |
| 4 | Check positive Leisure surplus in following month | `rollover=False` resets positive carry to `0`; rollover jars retain their prior net | Matches expected | Pass |

### TC-FIN-002 — Invalid transaction input

- **Priority:** P1
- **Type:** API/UI
- **Preconditions:** `HDFC` and `Leisure` exist.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Submit transaction with negative or zero amount (`0` or `-500`) | Request rejected with validation error (`422`); balances unchanged | Matches expected | Pass |
| 2 | Submit expense without required account | Request rejected with validation error (`422`); balances unchanged (`jar_id` is optional) | Matches expected | Pass |

### TC-FIN-003 — Account-to-account transfer

- **Priority:** P1
- **Type:** API/UI
- **Preconditions:** `HDFC` and `SBI` exist; `HDFC` can cover `10000` paise.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Transfer `10000` paise from `HDFC` to `SBI` | Transfer request succeeds; balance effects are a desired check, not currently asserted in Bruno | Matches expected | Pass |
| 2 | Attempt transfer from `HDFC` to itself | Rejected with `400`; balance effects are not currently asserted in Bruno | Matches expected | Pass |

### TC-FIN-004 — Non-master income and rounding remainder

- **Priority:** P2
- **Type:** API/UI
- **Preconditions:** Accounts and jars configured.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Record non-master income of `1000` paise into `FBI` | Income saves without master allocation; Bruno verifies jar allocation remains unchanged | Matches expected | Pass |
| 2 | Record master income of `1001` paise | Percentage shares are allocated; leftover paise go to Necessities | Matches expected | Pass |

### TC-FIN-005 — Edit and delete transaction

- **Priority:** P1
- **Type:** API/UI
- **Preconditions:** Existing expense of `2500` paise on `HDFC` / `Leisure`.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Edit expense amount from `2500` to `3000` paise | Edit succeeds; balance and jar effects are not currently asserted in Bruno | Matches expected | Pass |
| 2 | Delete the expense | Delete succeeds; balance and jar reversal are not currently asserted in Bruno | Matches expected | Pass |

### TC-FIN-006 — Insufficient account balance

- **Priority:** P1
- **Type:** API/UI
- **Preconditions:** `FBI` has insufficient balance for a `50000` paise expense.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Submit `50000` paise expense from `FBI` | Rejected with `400` (`ERR_INSUFFICIENT_BALANCE`); Bruno checks error, not unchanged balance | Matches expected | Pass |

### TC-FIN-008 — Negative jar balance and rollover

- **Priority:** P1
- **Type:** API/UI
- **Preconditions:** `Giving` (`rollover=True`) and `Leisure` (`rollover=False`) have known positive allocations in current month.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Overdraw Giving by `60000` paise | Current-month `available_amount` is `-4900` paise | Matches expected | Pass |
| 2 | Query next month without adding income | `carry_in` and `available_amount` are `-4900` paise; allocated and used are `0` | Matches expected | Pass |
| 3 | Overdraw Leisure; make cumulative prior net negative | Current-month balance is negative; next-month carry is `-7350` paise despite `rollover=False` | Matches expected | Pass |
| 4 | Query next month without adding income | `carry_in` and `available_amount` are `-7350` paise; allocated and used are `0` | Matches expected | Pass |

### TC-FIN-009 — Next-month income offsets negative jar carry

- **Priority:** P1
- **Type:** API
- **Preconditions:** flow has created Giving and Leisure history; next-month dates are generated by preflight.
- **Steps and expected results:**

| # | Action | Expected result | Actual result | Pass/Fail |
|---|---|---|---|---|
| 1 | Add expenses to set Giving and Leisure cumulative prior net to `-10000` paise each | Both jars have negative carry of `-10000` paise | Matches expected | Pass |
| 2 | Add next-month non-master income of `20000` paise directly to each jar | Each jar has next-month allocation of `20000` paise | Matches expected | Pass |
| 3 | Query next-month jar summaries | Both jars show `carry_in=-10000`, `allocated_amount=20000`, `used_amount=0`, `available_amount=10000`; applies to rollover and non-rollover jar | Matches expected | Pass |

## Bruno coverage gaps

- Failed PIN response is checked, but session absence after failure is not.
- Expired-session behavior is not covered.
- Rate limiting is documented for an isolated run, not part of the regular Bruno sequence.
- Transfer, rejected-transaction, insufficient-balance, edit, and delete requests check responses, but do not assert all resulting account/jar balances.

## Measurable results

Record measured results after execution. Do not estimate or invent values.

| Measure | Target | Actual | Evidence/command |
|---|---|---|---|
| Critical test cases passed | All | All passed | User-reported |
| Total cases passed / run | 10 / 10 | 10 / 10 | User-reported |
| High-severity open defects | 0 | 0 | User-reported |
| Account balance reconciliation variance | 0 | 0 | User-reported |
| Jar balance reconciliation variance | 0 | 0 | User-reported |

## Defects found

| ID | Test case | Steps to reproduce | Expected | Actual | Severity | Status |
|---|---|---|---|---|---|---|
| None | — | — | — | — | — | — |

## Summary

- Passed: All 10 test cases
- Failed: 0
- Blocked: 0
- Open defects: 0
