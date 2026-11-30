# ai_finance_overview

A local, single-user web app that will import bank statement files, categorize
transactions with transparent rules, and show spending, recurring payments, and
account movements. The user interface is German.

Your data stays on your computer: the app uses no cloud service, no telemetry,
and no AI service, and it never initiates payments.

**Status:** project scaffold. The app starts and shows an empty shell; it cannot
import or store anything yet. The roadmap is in the GitHub issues.

## Requirements

- Linux
- [Git](https://git-scm.com/)
- [uv](https://docs.astral.sh/uv/) 0.8 or newer (it installs Python 3.12 if
  needed)
- [Node.js](https://nodejs.org/) 22.12 or newer, with npm

## Set up

```bash
git clone https://github.com/codingwithmagga/ai_finance_overview.git
cd ai_finance_overview
```

```bash
(cd frontend && npm ci && npm run build)
```

```bash
(cd backend && uv sync)
```

## Start

```bash
(cd backend && uv run finance-overview)
```

Open <http://127.0.0.1:8000>. Stop the app with `Ctrl+C`.

This one process serves both the API and the built frontend. It listens on
`127.0.0.1` only. To use another port:

```bash
(cd backend && FINANCE_OVERVIEW_PORT=8123 uv run finance-overview)
```

After pulling changes, run the set-up commands again.

## Never commit financial data

This repository is public. Statements, archives, spreadsheets, databases, real
names, IBANs, and balances do not belong in it. `.gitignore` and a CI check
block the typical file types; see
[the privacy guard](docs/development.md#privacy-guard).

## Documentation

- [Project specification](docs/PROJECT_SPEC.md)
- [Architecture](docs/architecture.md)
- [Development](docs/development.md)
- [Testing](docs/testing.md)

## License

[GPL-3.0](LICENSE)
