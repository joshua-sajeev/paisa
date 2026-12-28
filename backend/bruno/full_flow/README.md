# Full Flow

Single sequential Bruno end-to-end API suite covering every backend endpoint (except `POST /demo/reset`, which lives in `../demo/` because it requires `DEMO_MODE=true`).

## Run Requirements

- Disposable local database with empty accounts and jars
- `DEMO_MODE=false` and PIN `123456`
- Recreate the local database before re-running (the flow leaves test data behind)
- Never run against shared or hosted demo data

## Sections

| Range | Coverage |
|---|---|
| `00`–`05` | Preflight (`GET /demo/mode`, dynamic IST dates), invalid/valid login, `GET /session`, empty DB checks |
| `06`–`24` | Accounts CRUD, primary switching, archive/unarchive, `400`/`409` validation, cleanup of temp Wallet & TBD accounts |
| `25`–`37` | Jars CRUD, details, archive/unarchive (temp jar stays archived), allocations update, remainder jar, `422` validation |
| `38`–`43` | Templates CRUD, archive/unarchive, delete |
| `44`–`57` | Multi-month master income/expense, statement, account balances, jar summaries, filtered transactions, allocations history, dashboard |
| `58`–`71` | Invalid transactions (`422`/`404`), transfers (`400`/success), non-master income, odd-amount rounding (`1001` paise), edit/get/delete |
| `72`–`84` | Negative jar balances, insufficient account balance (`400`, `ERR_INSUFFICIENT_BALANCE`), next-month negative carry and income offset |
| `85`–`86` | Logout (`204`) and protected route guard (`401`) |

## Notes

- Amounts use paise. Latest transactions use yesterday's date (or today on day 1 of a month).
- Next-month checks query explicit future date ranges; they do not change the system clock.
- Rate limiting (`POST /login`): `LOGIN_RATE_BURST=5`, `LOGIN_RATE_PER_MINUTE=5` returns `429` (`ERR_RATE_LIMITED`). Test rate limiting in an isolated run so subsequent logins from the same IP are not blocked.
- Negative jar carry is verified for rollover and non-rollover jars. In both cases, negative prior net carries into the next month; income in that month offsets the carry.
