# ai_finance_overview

A local, single-user web app that will import bank statement files, categorize
transactions with transparent rules, and show spending, recurring payments, and
account movements. The user interface is German.

Your data stays on your computer: the app uses no cloud service, no telemetry,
and no AI service, and it never initiates payments. If you switch it on, a
language model on your own computer suggests categories.

**Status:** early development. You can create accounts, import camt.052, CSV, and
Excel (.xlsx) files into the encrypted database after a preview, undo imports, and see which
periods each account covers. You can search transactions, sort them into
two-level categories by hand or with ordered rules, and work through an inbox of
uncategorized ones. Evaluations are not built yet; the
roadmap is in the GitHub issues.

## Requirements

- Linux
- [Git](https://git-scm.com/)
- [uv](https://docs.astral.sh/uv/) 0.8 or newer (it installs Python 3.12 if
  needed)
- [Node.js](https://nodejs.org/) 22.12 or newer, with npm
- A desktop keyring with the Secret Service interface, such as GNOME Keyring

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

## Start with a double click

Run this once, after the set-up:

```bash
./scripts/install_launcher.sh
```

It adds **Finanzübersicht** to the application menu and the desktop. A double
click rebuilds the frontend if it has changed, starts the app in a terminal
window, and opens the browser. If the app is already running, it only opens the
browser. Close the terminal window to stop the app.

If GNOME does not start the desktop icon, right-click it and choose "Allow
Launching". Run the script again after moving the repository. To remove the
entries, delete `finanzen-uebersicht.desktop` from the desktop and from
`~/.local/share/applications/`.

## Start from a terminal

```bash
(cd backend && uv run finance-overview)
```

Open <http://127.0.0.1:8000>. Stop the app with `Ctrl+C`.

This one process serves both the API and the built frontend. It listens on
`127.0.0.1` only. To use another port:

```bash
(cd backend && FINANCE_OVERVIEW_PORT=8123 uv run finance-overview)
```

After pulling changes, run the set-up commands again. The double-click start
does this on its own.

## Weekly import

Before the first import, create your accounts in the **Konten** area.

1. Export roughly the last 30 days of each account as camt.052 (XML or ZIP),
   as CSV (file name ending in `.csv`) if the bank offers nothing better, or as
   Excel (`.xlsx`), which is how some credit card banks export. Credit card
   purchases keep their purchase date and original amount. The settlement on
   the current account is suggested as a transfer in the **Umbuchungen** area;
   confirm it there, so that it does not count a second time.
2. Drop the files onto the start page, or choose them with the button.
3. For each file, check the account and the preview, decide uncertain entries,
   and confirm. Nothing is stored before that.
4. Look at the account list: it warns about periods that no import covers.

For the first CSV or Excel file of a bank, choose **Spalten zuordnen** and say what each
column means. The app saves this as a profile and recognizes later files by
their column names. If the bank changes them, map the columns again.

## Your data

The first start creates an encrypted database in
`~/.local/share/finance-overview/` and stores its key in the keyring.
**[Export the key](docs/development.md#the-database-key) and keep it safe:**
without it the data cannot be recovered. To try the app without touching your
data, use [demo mode](docs/development.md#demo-mode).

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
- [Paperless-ngx](docs/paperless.md): optional, read-only connection

## License

[GPL-3.0](LICENSE)
