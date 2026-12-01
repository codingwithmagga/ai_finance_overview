# Development

Set up the project as described in the [README](../README.md).

## Run with live reload

Use two terminals. Start the API:

```bash
(cd backend && uv run uvicorn --factory finance_overview.main:create_app --host 127.0.0.1 --port 8000 --reload)
```

Start the frontend:

```bash
(cd frontend && npm run dev)
```

Open the address that Vite prints. It forwards `/api` to port 8000 and
translates its own origin so that the access checks pass. This API command does
not open the database; start the app with `--demo` for that. The
development server does not send the security headers of the real app, so also
check changes against the built app.

## Demo mode

```bash
(cd backend && uv run finance-overview --demo)
```

It listens on port 8001 and uses its own database and keyring entry. Use it for
all development and testing; leave the real data alone. To start over, delete
`~/.local/share/finance-overview-demo/`.

## The database key

The first start creates the key and stores it in the keyring (GNOME Keyring or
another Secret Service). **Without the key the database is lost for good**, so
export it once and keep it somewhere safe and separate from backups of the
database, such as a password manager. This prints the key:

```bash
(cd backend && uv run keyring get finance-overview database-key)
```

Do not run it where the output is recorded or shared, such as a screen share or
an AI assistant's terminal, and never put the key into the repository.

To restore it, for example on a new computer, run this and paste the key at the
prompt:

```bash
(cd backend && uv run keyring set finance-overview database-key)
```

Then copy the database back to
`~/.local/share/finance-overview/finance-overview.sqlite3` while the app is not
running.

## Dependencies

Add backend packages with `uv add <name>` (`--dev` for tools) and frontend
packages with `npm install <name>`. Commit `uv.lock` and `package-lock.json`.

## Privacy guard

`scripts/check_tracked_files.py` fails when Git tracks a statement file,
archive, spreadsheet, or database. CI runs it on every pull request; run it
before pushing:

```bash
python3 scripts/check_tracked_files.py
```

- Invented fixtures in `backend/tests/fixtures/` are the only exception.
- The extension list lives in the script and in `.gitignore`. Change both; a
  test compares them.
- The guard checks file **names** of the current state only. It does not look
  inside files or into earlier commits, and it cannot tell invented data from
  real data. Review every diff for private data.
- CI runs after a push. If real data was pushed, removing the file is not
  enough: the history has to be cleaned, and the data counts as published.

## Workflow

One issue, one branch `feature/MJS/<task-name>`, one pull request. The owner
merges. Documentation and code are in English; UI text is German and lives in
`frontend/src/i18n/`.
