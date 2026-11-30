# Architecture

## Current state

```text
Browser -> http://127.0.0.1:<port>
             FastAPI (one process)
               /api/*   JSON API (currently /api/health)
               /*       built frontend from frontend/dist
```

| Path | Content |
| --- | --- |
| `backend/src/finance_overview/main.py` | App factory, API routes, security headers |
| `backend/src/finance_overview/__main__.py` | Everyday launcher; with `--open-browser` it opens the browser and never starts twice |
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
| Database | SQLite encrypted with SQLCipher, to be evaluated in issue 2 |
| Deployment | No Docker: the database key will live in the operating system keyring, which is hard to reach from a container |

SQLAlchemy and Alembic are installed but unused. There is deliberately no
database or migration setup before encryption is decided.

TypeScript stays on 6.0 until `typescript-eslint` supports version 7.

## Privacy and security

- `scripts/start.sh` may download packages while updating the installation
  (`npm ci`, `uv run`). The running app makes no network requests.

- The launcher always binds to `127.0.0.1`; the address is not configurable.
- A Content-Security-Policy makes the browser refuse resources and connections
  to other hosts. Inline styles are allowed because MUI injects them.
- FastAPI's interactive API documentation is disabled because it loads scripts
  from a CDN.
- FastAPI's built-in telemetry is switched off explicitly, so environment
  variables cannot enable an export.
- Fonts come from the system.

**Not yet in place:** Host and Origin checks, encrypted storage, and demo mode
arrive with issue 2. Until then the app holds no data.
