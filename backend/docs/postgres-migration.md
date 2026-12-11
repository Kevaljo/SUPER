# SAMAJH — SQLite → PostgreSQL migration plan

Status: **planned, not started.** The application currently runs on SQLite
(`backend/app/db.py`, file at `backend/app/runtime/samajh.db`). This document is the
cut-over plan for when the single-writer limit becomes real.

## 1. When to migrate

Do not migrate on user count. Migrate when one of these is true:

- You need more than one uvicorn worker or more than one machine serving the API.
- Sustained write rate on `sessions` exceeds roughly 50 writes/second.
- `audit_logs` passes a few million rows and you need partitioning or archival.
- You want managed backups, point-in-time recovery, or read replicas.

Until then, the cheaper fixes are: debounce the `last_seen_at` UPDATE in
`resolve_session` (`backend/app/services/auth_service.py:169-172`), keep a single
worker, and serve audio as static files instead of through `FileResponse`.

## 2. Target architecture

```
FastAPI (2+ workers, stateless)
   ├── psycopg 3 pool ──────────► PostgreSQL 16 (managed: Neon / Supabase / RDS)
   ├── Redis (session cache, rate limits)        optional phase 2
   └── object storage (S3-compatible) + CDN       audio and PDF
```

Clinical payloads stay off the database: guide JSON and MP3/PDF live on disk today
(`backend/app/services/storage_service.py`) and move to object storage, not into
Postgres. The database keeps the index row only, exactly as it does now.

## 3. Schema translation

| SQLite today | PostgreSQL | Code impact |
|---|---|---|
| `TEXT PRIMARY KEY` (UUIDs) | `uuid` or `text` | none if kept as `text` |
| `users`/`sessions`/`audit_logs` timestamps as ISO `TEXT` | keep `TEXT` for cut-over, convert to `timestamptz` later | none |
| `guides.created_at/expires_at` as `REAL` epoch | `double precision` | none — `time.time()` comparisons unchanged |
| `INTEGER DEFAULT 1` (`is_active`) | `boolean` + `DEFAULT true` | reads return `True`/`False`; admin UI already treats it as boolean |
| `PRAGMA foreign_keys = ON` (`db.py:94`) | always on | delete the pragma |
| `CREATE INDEX IF NOT EXISTS` (`db.py:39-73`) | same syntax | none |

Keep `guides.expires_at` as `double precision` — every query compares it to
`time.time()`, so a `timestamptz` conversion would touch more code than it earns.

## 4. Code inventory

41 `conn.execute(...)` sites across five modules:

| File | Calls | Notes |
|---|---|---|
| `app/services/admin_service.py` | 12 | read-heavy, straightforward |
| `app/services/auth_service.py` | 11 | session lifecycle, hot path |
| `app/services/user_service.py` | 8 | custom terms, audit |
| `app/services/storage_service.py` | 6 | guide index, TTL purge |
| `app/db.py` | 4 | schema, connect, migrate |

Mechanical changes, applied once and uniformly:

1. **Placeholders.** Every `?` becomes `%s`. This is the bulk of the diff and the
   main source of silent bugs, because a missed `?` fails at runtime, not import.
2. **Row factory.** `sqlite3.Row` → `psycopg.rows.dict_row`. `dict(row)` calls keep
   working; `row["column"]` keeps working.
3. **Integrity errors.** `sqlite3.IntegrityError` is caught in two places —
   `app/routers/auth.py:71` (duplicate email) and
   `app/services/user_service.py:84` (duplicate term). Add a single alias in `db.py`
   (`IntegrityError = psycopg.errors.UniqueViolation`) and import it from there, so
   routers never name a driver.
4. **Connection context manager.** Keep the `connect()` façade in `db.py:91-102`
   (commit on success, rollback on error) but back it with a
   `psycopg_pool.ConnectionPool`. Callers must not change.
5. **Schema bootstrap.** Replace `conn.executescript(SCHEMA)` (`db.py:109`) with
   numbered SQL files run by Alembic. Delete `_migrate` (`db.py:113-124`) — it is
   SQLite-specific `PRAGMA table_info` logic.
6. **Config.** Add `DATABASE_URL`. Keep SQLite as the default for local development
   so tests and contributors need no Postgres.

## 5. Execution phases

1. **Introduce the façade.** Make `db.py` choose a driver from `DATABASE_URL`.
   Services keep importing `db.connect()` and nothing else changes. Ship this alone;
   SQLite remains the default.
2. **Port the queries.** Placeholder conversion plus the `IntegrityError` alias.
   Run the existing pytest suite against both drivers.
3. **Add a Postgres service to CI.** `docker-compose.yml` with `postgres:16`; run
   pytest twice with `DATABASE_URL` pointing at each database.
4. **Rehearse the data migration** on a copy: export from SQLite, load into Postgres,
   then verify counts and a few known rows.
5. **Cut over** in a maintenance window: stop the API, take a final SQLite copy, run
   the loader, start the API against Postgres, then re-run the smoke script.
6. **Keep SQLite write-disabled** as a read-only backup until the next expiry cycle
   is clean.

## 6. Data migration mechanics

Because every identifier is a UUID and no table uses `AUTOINCREMENT`, there are no
sequence collisions. Copy table by table in dependency order: `users` →
`sessions` → `user_custom_terms` → `guides` → `audit_logs`. Use a small Python
script that reads with `sqlite3` and writes with `psycopg` using `execute_many`;
at current sizes the whole dataset is tens of megabytes, so no `COPY` staging is
required. Verify with row counts plus spot checks on `users.email` and
`guides.expires_at`.

## 7. Rollback

Keep the SQLite file untouched after cut-over. Rollback is: stop the API, point
`DATABASE_URL` back at SQLite, start it. Any writes accepted against Postgres during
the window are lost — which is why the cut-over happens in a maintenance window, not
under live traffic.

## 8. What this plan does not solve

- **Rate limiting** lives in an in-memory dict (`auth_service._rate_buckets`), so it
  is per-process. It must move to Redis before you run multiple workers, or limits
  simply stop applying.
- **Audio serving.** Moving audio to object storage and a CDN is a separate change
  from the database and should land before or with the cut-over.
- **TTS is synchronous** inside the publish request. At volume this needs a queue,
  independent of which database you use.

## 9. Effort

Roughly 2–3 days for phases 1–3, plus a day for the migration rehearsal and cut-over.
The risk is concentrated in phase 2: placeholder conversion is mechanical but easy to
miss, and the type of a missed site is a runtime error rather than a test failure.
