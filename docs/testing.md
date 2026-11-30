# Testing

Use invented data only, including in fixtures and screenshots.

## Backend

```bash
(cd backend && uv run pytest)
```

```bash
(cd backend && uv run ruff check --config pyproject.toml . ../scripts)
```

```bash
(cd backend && uv run ruff format --config pyproject.toml --check . ../scripts)
```

The tests cover the app factory, the security headers, the launcher (including
the loopback binding and browser opening), the double-click scripts (with
stand-ins for `npm` and `uv`), and the privacy guard. The guard tests create temporary
Git repositories and show that a tracked statement file is rejected.

## Frontend

```bash
(cd frontend && npm test)
```

```bash
(cd frontend && npm run lint)
```

```bash
(cd frontend && npm run build)
```

`npm run build` also runs the type check. Tests use Vitest and Testing Library
and query by accessible roles and text.

## Manual check: no external requests

Build and start the app, open it with the browser's network view, and reload.
Every request must go to `127.0.0.1`.

## CI

`.github/workflows/ci.yml` runs the privacy guard, the backend checks, and the
frontend checks for pull requests and for pushes to `main`. End-to-end tests are
out of scope for now.
