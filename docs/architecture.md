# Architecture

## Current state

```text
Browser -> http://127.0.0.1:<port>
             FastAPI (one process)
               /api/*   JSON API: health and accounts
               /*       built frontend from frontend/dist
             storage  encrypted database in the user data directory
```

| Path | Content |
| --- | --- |
| `backend/src/finance_overview/main.py` | App factory, API routes, security headers |
| `backend/src/finance_overview/__main__.py` | Everyday launcher; with `--open-browser` it opens the browser and never starts twice |
| `backend/src/finance_overview/access.py` | Host and Origin checks |
| `backend/src/finance_overview/safe_errors.py` | Errors and log entries without data |
| `backend/src/finance_overview/storage/` | Data profiles, key handling, encrypted database, tables, and migrations |
| `backend/src/finance_overview/money.py` | Money type and exact decimal parsing |
| `backend/src/finance_overview/statements.py` | Normalized records, notices, and errors of the parsers |
| `backend/src/finance_overview/parsers/` | camt.052 parser, bounded XML and ZIP reading |
| `backend/src/finance_overview/accounts.py` | Accounts API |
| `backend/src/finance_overview/demo.py` | Generator for invented demo data |
| `backend/src/finance_overview/dev.py` | API for development with live reload, demo data only |
| `backend/src/finance_overview/config.py` | Host names, ports, and import limits |
| `scripts/start.sh` | Double-click start: rebuilds an outdated frontend, then runs the launcher |
| `scripts/install_launcher.sh` | Creates the desktop and menu entries |
| `frontend/src/api/` | API client; validates every response |
| `frontend/src/i18n/` | Translation layer, German by default |
| `scripts/check_tracked_files.py` | Privacy guard |

## Data flow

Built up to the parser; nothing calls it yet.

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

## Data model

| Table | Content |
| --- | --- |
| `accounts` | Name and type: `checking`, `credit_card`, `settlement`, `securities` |
| `import_batches` | Import origin: account, source name and format, import time (UTC) |
| `transactions` | Account, import batch and position in the source, status (`booked`, `pending`), amount, booking and value date, counterparty name and IBAN, purpose, end-to-end, mandate, creditor, and bank references |

- Every transaction belongs to one import batch, and both to the same account.
- Accounts and import batches that have transactions cannot be deleted.
- Identical transactions are allowed; duplicates are a matter of the import.
- Only pending transactions may lack a booking date.
- Details that a bank does not state are `NULL`.
- Accounts have no currency of their own: each transaction states its currency.
  Security quantities are not stored yet.

### Money

An amount is an integer number of minor units plus an ISO 4217 currency code
(`money.Money`).

- `parse_amount` accepts plain decimals such as `-12.34`. Digits beyond the
  precision of the currency must be zeros; nothing is rounded.
- Amounts are limited to ±(2^53 − 1) minor units, which JSON and the browser
  represent exactly.
- Only the currencies listed with their decimal places in `money.py` are
  accepted. Add missing ones there.
- The database rejects non-integers and amounts outside the range.

### Migrations

The migrations in `storage/migrations/versions/` are the only way to change the
schema. `storage.schema.upgrade_schema` runs all missing ones in one
transaction at every start. A database of a newer app version is refused and
left unchanged.

Foreign keys are enforced during migrations. A change that rebuilds a table to
which others refer therefore fails; such a migration needs `upgrade_schema` to
switch the enforcement off before the transaction begins and to run
`PRAGMA foreign_key_check` before it ends.

## Parsers

A parser is a pure function: bytes in, `statements.ParseResult` or a
`StatementFileError` out. It has no database, network, or file system access.
The whole input is read or refused; no entry is left out.

A result holds one `Statement` per report: account IBAN, opening and closing
balance if stated, and transactions. `position` counts the transactions from zero
over the whole input.

An error holds a `Problem` code and a location: file number within an archive,
line, column, entry number, and element path. It never quotes the file, and
archive members are named by number because banks put account numbers into file
names.

Files are untrusted. The limits are `config.ImportLimits`:

| Limit | Value |
| --- | --- |
| One XML file | 10 MiB |
| ZIP archive | 10 MiB, unpacked 50 MiB |
| Files in an archive | 1000 |
| XML elements per file | 500,000, nested at most 50 deep |

XML files with a document type definition are refused, so they cannot declare
entities. Archives are unpacked in memory only; they may hold stored or deflated
`.xml` files and folders, without encryption.

### camt.052

`parsers.camt052.parse_camt052` accepts one XML file or a ZIP archive, in the
message versions `camt.052.001.02` and `camt.052.001.08`.

| Topic | Behavior |
| --- | --- |
| Status | `BOOK` is booked, `PDNG` pending. Other values, including `INFO`, fail the file. |
| Dates | A booked entry needs a booking date. The day is taken as written, without time zone conversion. |
| Sign | Given by `CdtDbtInd`. `RvslInd` only sets the reversal flag: the direction already describes the reversal. |
| Counterparty | The party whose IBAN is not that of the account. Otherwise the creditor for outgoing money and the debtor for incoming money, the other way round for reversals. |
| Creditor ID | The creditor's private identification with the scheme `SEPA`, or the only one without a scheme |
| Purpose | The unstructured remittance lines, separated by line breaks. Structured remittance data is not read. |
| Placeholders | `NOTPROVIDED` and `NONREF` count as absent |
| Batches | Split if there are several details whose amounts, in the currency of the entry, add up to it |
| Whole batches | Otherwise one transaction with what all details agree on (nothing if some are missing), and the notice `batch_not_split` |
| Bank reference | That of the entry, else of its only detail. Parts of a split batch keep only a reference of their own. |
| Balances | Opening is `OPBD`, else `PRCD`; closing is `CLBD`. Other kinds are ignored. Whether they add up is checked by the import. |

## API

| Request | Result |
| --- | --- |
| `GET /api/health` | `{"status": "ok"}` |
| `GET /api/accounts` | Accounts in the order of their creation: `id`, `name`, `type` |
| `POST /api/accounts` with `name` and `type` | `201` and the new account |
| `PATCH /api/accounts/{id}` with `name` | The renamed account; `404` `account_not_found` |

Names are trimmed, have 1 to 100 printable characters, and need not be unique.
The type cannot be changed. Unknown fields and other invalid input get `422`.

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
- Demo mode fills a database without accounts with invented data for the last
  13 months up to the day of that start. Existing data is never changed.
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
