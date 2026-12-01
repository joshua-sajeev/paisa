# Python backend

Install dependencies and start the API:

```sh
uv sync
uv run backend-python
```

Set `DB_USER`, `DB_PASSWORD`, and `DB_NAME` before startup. `DB_HOST`,
`DB_PORT`, and `DB_SSLMODE` are optional. Account route authentication is not
wired yet.

The API serves `/health` and `/api/v1/accounts`. Account listings exclude
archived accounts by default; pass `?include_archived=true` to include them.
Route that account path to Python through the local or deployment proxy; keep
other `/api/v1` paths on Go.
