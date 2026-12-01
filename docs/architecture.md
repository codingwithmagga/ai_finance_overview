# Architecture

## Current state

```text
Browser -> http://127.0.0.1:<port>
             FastAPI (one process)
               /api/*   JSON API (currently /api/health)
               /*       built frontend from frontend/dist
             storage  encrypted database in the user data directory
```

| Path | Content |
| --- | --- |
| `backend/src/finance_overview/main.py` | App factory, API routes, security headers |
| `backend/src/finance_overview/__main__.py` | Everyday launcher; with `--open-browser` it opens the browser and never starts twice |
| `backend/src/finance_overview/access.py` | Host and Origin checks |
| `backend/src/finance_overview/safe_errors.py` | Errors and log entries without data |
| `backend/src/finance_overview/storage/` | Data profiles, key handling, encrypted database |
| `backend/src/finance_overview/config.py` | Host names and ports |
| `scripts/start.sh` | Double-click start: rebuilds an outdated frontend, then runs the launcher |
| `scripts/install_launcher.sh` | Creates the desktop and menu entries |
| `frontend/src/api/` | API client; validates every response |
| `frontend/src/i18n/` | Translation layer, German by default |
| `scripts/check_tracked_files.py` | Privacy guard |

## Planned data flow

```text
file -> parser (per format, no database) -> normalization -> matching
     -> preview and confirmation -> encrypted database -> rules -> API -> UI
```

## Decisions

| Area | Choice |
| --- | --- |
| Backend | Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic, `uv` |
| Frontend | React, TypeScript, Vite, MUI, npm |
| Tests | pytest, Ruff, Vitest, Testing Library, ESLint |
| Database | SQLite encrypted with SQLCipher through `sqlcipher3` |
| Key storage | Secret Service keyring of the desktop, through `keyring` |
| Deployment | No Docker: the database key lives in the operating system keyring, which is hard to reach from a container |

There are no tables yet. The data model and the Alembic migrations come with
issue 3.

TypeScript stays on 6.0 until `typescript-eslint` supports version 7.

### SQLCipher evaluation (issue 2)

Evaluated in November 2026 with `sqlcipher3` 0.6.5 (SQLCipher 4.20.0, SQLite
3.54.1), SQLAlchemy 2.1.9, and Alembic 1.20.1 on Linux x86-64 with Python 3.12.
**Result: dependable enough; adopted.**

| Checked | Result |
| --- | --- |
| Content of the database, rollback journal, and WAL files | Encrypted |
| Wrong key, no key, standard `sqlite3` | Refused; file unchanged |
| SQLAlchemy ORM, constraint errors, 8 writing threads | Work |
| Alembic upgrade, downgrade, and batch table changes | Work |
| Failed schema change | Rolled back, only with the settings below |
| Process killed during a write | Recovered; integrity checks pass |

Consequences, all implemented in `storage/database.py`:

- The engine uses its own connection function with a raw 256-bit key. The key
  is not part of the database URL, which SQLAlchemy's `pysqlcipher` dialect
  would require.
- The driver's implicit transactions are off and SQLAlchemy sends `BEGIN`.
  Otherwise a failed migration leaves the database half changed.
- Alembic must use this engine: pass a connection to the migration environment
  instead of configuring a URL.
- SQLCipher's own log output is off.
- Plain SQLite silently ignores a key, so the app checks that SQLCipher is
  really in use.
- Temporary tables and indices stay in memory (the build's default).

Accepted risks: `sqlcipher3` is a small project by one maintainer (the author of
`peewee`). Its wheels bundle SQLCipher and OpenSSL, so security fixes arrive
only through package updates (`uv lock --upgrade-package sqlcipher3`). The
database format is plain SQLCipher 4 and does not depend on this binding.
`sqlcipher3-binary` and `pysqlcipher3` lag behind or are unmaintained.

## Data and keys

| | Everyday use | Demo mode (`--demo`) |
| --- | --- | --- |
| Directory in `$XDG_DATA_HOME` (default `~/.local/share`) | `finance-overview/` | `finance-overview-demo/` |
| Database | `finance-overview.sqlite3` | `demo.sqlite3` |
| Keyring service | `finance-overview` | `finance-overview-demo` |
| Port | 8000 | 8001 |

- Directories have mode `0700`, files `0600`. Looser modes are tightened.
- A data directory inside the repository, a symbolic link, or a directory of
  another user is refused.
- A key is created only while there is no database content. It is read back from
  the keyring before the database is created.
- A missing, malformed, or wrong key, or an unavailable keyring, stops the
  start. There is no unencrypted fallback and no key is overwritten.
- Demo mode never reads the real keyring entry, so it cannot decrypt the real
  database even if that file were copied into the demo directory.
- If the database file is missing, an empty one is created. Moving or deleting
  the data directory therefore looks like a fresh installation. A different
  `XDG_DATA_HOME` (some sandboxed terminals set one) has the same effect.

Encryption protects the file, for example in a backup or on a stolen disk. It
does not protect against programs running as the same user while the keyring is
unlocked: they can read the key.

## Privacy and security

- `scripts/start.sh` may download packages while updating the installation
  (`npm ci`, `uv run`). The running app makes no network requests.

- The launcher always binds to `127.0.0.1`; the address is not configurable.
- Requests need the Host `127.0.0.1:<port>` or `localhost:<port>`; this stops
  DNS rebinding. Requests other than `GET`, `HEAD`, and `OPTIONS`, and all
  WebSockets, additionally need the matching `Origin`.
- Other users and programs on this computer can reach the port: there is no
  login.
- There is no access log. Unexpected errors are logged with their type and code
  location but without their message; invalid input is not echoed back.
  Database errors hide the statement parameters.
- A Content-Security-Policy makes the browser refuse resources and connections
  to other hosts. Inline styles are allowed because MUI injects them.
- FastAPI's interactive API documentation is disabled because it loads scripts
  from a CDN.
- FastAPI's built-in telemetry is switched off explicitly, so environment
  variables cannot enable an export.
- Fonts come from the system.
