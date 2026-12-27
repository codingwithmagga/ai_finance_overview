# Development

Set up the project as described in the [README](../README.md).

## Run with live reload

Use two terminals. Start the API:

```bash
(cd backend && uv run uvicorn --factory finance_overview.dev:create_app --host 127.0.0.1 --port 8000 --reload --no-access-log)
```

Start the frontend:

```bash
(cd frontend && npm run dev)
```

Open the address that Vite prints. It forwards `/api` to port 8000 and
translates its own origin so that the access checks pass. This API command uses
the demo database. Stop the everyday app first: both use port 8000. The
development server does not send the security headers of the real app, so also
check changes against the built app.

A running app serves `frontend/dist` from the checkout, so `npm run build`
replaces its user interface at once, while its backend stays as it was started.
An open page then asks to be reloaded when it opens an area whose code was
replaced.

## Demo mode

```bash
(cd backend && uv run finance-overview --demo)
```

It listens on port 8001 and uses its own database and keyring entry. Use it for
all development and testing; leave the real data alone. `.claude/launch.json`
starts the same command for the preview of Claude Code, so an AI assistant
checks changes against the demo data only.

A demo database without accounts is filled with invented data (`demo.py`): six
accounts with transactions for the last 13 months (the depot holds monthly savings plan purchases of an invented fund; the savings account gets a monthly deposit from the checking account and interest every three months; the building savings account gets a monthly deposit from the checking account, interest and a fee every December, and invented terms), a few rules that categorize some of them (the default categories come from the migrations), and three contracts: one with a deadline within the default lead time, one that runs on indefinitely, and one without a notice period. Each account with one currency states a closing balance, so the dashboard has balances to show; the building savings account states none, like a hand-written file, and its balance is computed. Their invented IBANs
(`DE00…01` to `DE00…05`) assign matching files to them; a demo database from
before step 5 has no such assignment. The data depends only on the
date of that start and is not extended later. To start over with current dates,
delete `~/.local/share/finance-overview-demo/`.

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
running. A backup from the app (below) does not need the key.

## Backup and restore

Create a backup in the **Datensicherung** area while the app runs. It asks for a
passphrase of at least 12 characters and downloads
`finanzuebersicht-<date>.backup`. The backup holds all data and is encrypted
with that passphrase, independently of the keyring. **Without the passphrase
the backup is lost**: keep it in a password manager, and keep the backup file
outside this computer.

To restore, stop the app and run:

```bash
(cd backend && uv run finance-overview --restore /path/to/finanzuebersicht-2026-07-05.backup)
```

Add `--demo` to restore into the demo data instead. If the app is still
running with the same data, the command stops before asking for anything.
Otherwise it asks for the passphrase, checks the whole backup, and only then
replaces the data; the app cannot start until the restore is done. A wrong
passphrase, a damaged file, a backup of a newer app version, or a running app
leaves everything as it was. The replaced database stays next to the new one as
`finance-overview.sqlite3.before-restore`; delete it once the restored data
looks right.

- **On a new computer:** set up the project as described in the
  [README](../README.md), then run the restore command. It creates a new key in
  the keyring.
- **After losing the keyring entry:** the app refuses to start. Run the restore
  command with the latest backup; it creates a new key. The old database cannot
  be read without its old key and is kept as `.before-restore`.
- **After a crash:** if the restore reports an unfinished write, start the app
  once and stop it again, then restore.

Backups made before a schema change are brought up to date while restoring.

### Automatic backups

The app can also write backups on its own. In **Datensicherung** under
**Automatische Sicherung**, switch it on and choose:

- **Folder:** an absolute path, ideally on another disk or a mounted network
  share. A folder inside this repository is refused; one on the same disk as
  the data is accepted with a warning, because a disk failure would take both.
- **Interval:** daily or weekly. The app checks every 15 minutes while it runs
  and at every start, so a run missed while it was closed follows at the next
  start. If nothing changed since the last backup, no new file is written.
- **Number to keep:** 1 to 100. Older automatic backups are deleted; any other
  file in the folder is never touched.
- **Passphrase:** at least 12 characters. It is stored in the keyring as
  `backup-passphrase`, next to the database key, so that the app can back up
  without you. **A disk failure loses the keyring too**: keep the passphrase in
  a password manager or on paper as well. Without it no backup can be restored.
  Switching automatic backups off removes it from the keyring.

Each file is called `finanzuebersicht-auto-<UTC time>.backup`, for example
`finanzuebersicht-auto-2026-07-05T083000Z.backup`. It is restored like any other
backup, with `--restore` and the passphrase. The page shows the last backup and
warns when the last run failed or when there has been no current backup for
more than two intervals. **Jetzt sichern** writes one at once.

## Changing the schema

Add a file with the next revision number to
`backend/src/finance_overview/storage/migrations/versions/`, set its
`down_revision` to the previous one, and adjust `storage/models.py`. Never edit
a migration that is already on `main`. The migrations are written by hand; a
test fails if they differ from the models, except for check constraints, which
are only in the migrations. See [migrations](architecture.md#migrations).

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
