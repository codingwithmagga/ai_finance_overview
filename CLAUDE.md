# AI Finance Overview – Guidelines for Claude

This file is the entry point for AI-assisted work in this repository.

## Project context

A local, single-user web app that imports bank statement files, categorizes
transactions with transparent rules, and shows spending, recurring payments,
and account movements. The application uses no AI service; an optional language
model on the user's own computer can suggest categories.

The roadmap and acceptance criteria live in the GitHub issues. Read the issue
and the issues it depends on before starting work. Read the project documents
that match the affected area:

- [Project specification](docs/PROJECT_SPEC.md)
- [Architecture](docs/architecture.md)
- [Development](docs/development.md): commands, privacy guard
- [Testing](docs/testing.md): all checks to run
- [Paperless-ngx](docs/paperless.md): setup of the optional connection

Path-specific rules are in `.claude/rules/` and load when matching files are
touched:

- Backend (`backend/**/*.py`): [backend rules](.claude/rules/backend.md)
- Frontend (`frontend/src/**/*.{ts,tsx}`): [frontend rules](.claude/rules/frontend.md)

## Core product requirements

### Privacy

- Treat this as a public repository handling private data. Never add real
  statements, transactions, names, IBANs, balances, databases, or keys to code,
  tests, fixtures, screenshots, issues, commits, or pull requests.
- Use only invented data in tests and demos. Do not anonymize real data into
  fixtures; write new examples instead.
- Never open, read, or query the user's real data directory. Run the app
  against the demo database only.
- Keep real data outside the repository, encrypted, and readable only by the
  user. If the key is missing, fail; never fall back to unencrypted storage.
- Make no network requests at runtime: no telemetry, CDN assets, remote fonts,
  or external APIs. Any exception needs an explicit decision by the owner.
- The first allowed exception is the optional, read-only connection from the
  backend to the user's own Paperless-ngx instance (issue 33). It is off by
  default, never written to, and never called from the browser. Its token lives
  only in the keyring and never reaches the frontend, the database, or logs.
  Accept loopback addresses; others only after a confirmation and over HTTPS
  with certificate verification. Use short timeouts, no retries, no redirects,
  bounded responses, and validate every response.
- The second allowed exception is the optional fetch of closing prices from
  EODHD (issue 85). It is off by default and runs in the backend only, on
  request or once a day if the user switches that on. The host is fixed; send
  nothing but the key and the ISIN of a held security, or for a held
  cryptocurrency from the configured list its ticker and the exchange rate it
  needs; never quantities, amounts, or names. The key lives only in the keyring. EODHD takes it as a
  query parameter, so never log a request address or put it into an error. The
  same limits hold: HTTPS with certificate verification, short timeouts, no
  retries of a request, no redirects, bounded and validated responses. Tests
  never reach the service.
- The third allowed exception is the optional connection to a language model in
  Ollama on this computer, which suggests categories. It is off by default and
  runs in the backend only, on request. The address is fixed to the loopback
  interface; refuse models that Ollama passes on to its cloud. Send only payee,
  purpose, direction, and category names, without IBANs and long numbers; never
  amounts, dates, or accounts. Never log or store questions or answers. An
  answer may take minutes, so its timeout is longer; the other limits hold: no
  retries, no redirects, bounded and validated responses. Nothing is
  categorized until the user confirms it. Tests never reach the real Ollama.
- Treat document text from Paperless as untrusted: read a bounded part, show
  it as plain text, and never store or log it. Values suggested from it come
  from transparent rules; the user confirms each one. Using an AI model
  for anything but category suggestions needs the owner's decision (a local one
  first; a cloud service never by default).
- Bind to the loopback interface only and reject foreign Host and Origin
  headers.
- Never write amounts, names, IBANs, or purposes to logs or error messages.
- The app is read-only towards banks. Never add payment initiation, and never
  store bank credentials.

### Correctness

- Store money as integer minor units plus a currency. Never use floats for
  money. Parse decimals exactly and reject values that do not fit.
- Never add up different currencies.
- Importing the same data twice must not change the result. Two genuinely
  identical transactions must both survive.
- Never discard a transaction silently. Uncertain matches go to the user;
  unreadable entries fail the import with a clear location.
- Confirm an import in one database transaction, and keep every import
  reversible.
- Pending transactions never count towards totals.
- Transfers between own accounts are neither income nor expense.
- Manual decisions always win over rules and heuristics, and survive re-runs.
- Treat every imported file as untrusted: no external XML entities, bounded
  file and archive sizes, no extraction to disk.

## Working approach

- Understand the affected code, existing tests, and documented behavior before
  changing files.
- Split larger changes into small, independently verifiable steps. Identify
  affected backend, frontend, API, documentation, and test surfaces first.
- For behavior changes, use Red–Green–Refactor whenever practical: write a
  test, see it fail for the intended reason, implement the smallest change,
  then refactor. For other changes, state which validation is appropriate.
- For bug fixes, first reproduce the bug with a failing regression test based
  on invented data.
- Add integration tests where they cover meaningful boundaries, especially
  file to database and API to database. Keep focused unit tests for parsers,
  matching, and edge cases. Do not reduce coverage merely to reduce test count.
- E2E tests are out of scope for now; do not introduce them unless requested.
- Preserve existing behavior and public contracts unless a change is requested.
- Make small assumptions explicit. Ask when different interpretations would
  materially change the implementation.
- Keep errors explicit; do not hide failures behind broad catches, silent
  defaults, or success-shaped fallbacks.
- Validate API data on both sides of the boundary. Treat parsed frontend
  response JSON as `unknown` and validate it before use.
- Update affected tests, documentation, and these instructions with every
  change, and leave unrelated documents alone.
- Before adding a dependency, check the standard library and existing
  dependencies, and prefer established, maintained packages.

## Definition of done

- The issue's acceptance criteria are met and covered by relevant tests.
- Tests, linters, type checks, and builds relevant to the change pass.
- The code is readable, without unnecessary duplication or unrelated changes.
- The final diff was reviewed for private data.

## Project conventions

- Write documentation, code comments, issues, and commits in English. The UI is
  German by default; keep UI text in the translation layer.
- Keep configuration values in configuration rather than scattering them.
- Prefer descriptive names, small functions and components, early returns, and
  explicit dependencies. Avoid dead code, magic values, and speculative
  abstractions. Comments explain why, not what.
- Create a task-specific feature branch for every task from the freshly fetched
  `origin/main` (for example, `feature/MJS/<task-name>`). Create it without
  tracking `origin/main`, then push it with
  `git push --set-upstream origin <branch-name>`.
- Do not push to `main` or merge locally. Prepare a pull request; the owner
  merges it through the GitHub UI after checks pass. If the owner asks for it,
  merge that pull request with `gh pr merge`, but only once all checks are
  green. Never bypass a failed, pending, or missing check.
- Commit and push only when the owner asks for it.
- Verify a stage's acceptance criteria before starting the next stage.
