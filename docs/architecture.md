# Architecture

## Current state

```text
Browser -> http://127.0.0.1:<port>
             FastAPI (one process)
               /api/*   JSON API: health, accounts, imports, CSV profiles, transactions, categories, rules, category suggestions, transfers, recurring payments, contracts, securities, market prices, the dashboard, the net worth, backups, the Paperless settings, document links, receipt suggestions, and contract documents
               /*       built frontend from frontend/dist
             storage  encrypted database in the user data directory
             keyring  database key and, if set, the Paperless token and the price service's key
             -> Paperless-ngx (optional, read-only, only from the backend)
             -> EODHD, closing prices (optional, read-only, only from the backend)
             -> Ollama on this computer, category suggestions (optional, only from the backend)
```

| Path | Content |
| --- | --- |
| `backend/src/finance_overview/main.py` | App factory, API routes, security headers |
| `backend/src/finance_overview/__main__.py` | Everyday launcher; with `--open-browser` it opens the browser and never starts twice; `--restore` restores a backup |
| `backend/src/finance_overview/access.py` | Host and Origin checks |
| `backend/src/finance_overview/safe_errors.py` | Errors and log entries without data |
| `backend/src/finance_overview/storage/` | Data profiles, key handling, encrypted database, tables, migrations, and backups (`backup.py`) |
| `backend/src/finance_overview/money.py` | Money type and exact decimal parsing |
| `backend/src/finance_overview/statements.py` | Normalized records, notices, and errors of the parsers |
| `backend/src/finance_overview/parsers/` | camt.052, CSV, and broker CSV parsers, CSV profile, bounded XML and ZIP reading |
| `backend/src/finance_overview/accounts.py` | Accounts API |
| `backend/src/finance_overview/account_changes.py` | Changing the type of an account, and deleting an account with what it holds |
| `backend/src/finance_overview/imports.py` | Import API |
| `backend/src/finance_overview/transactions.py` | Transaction API: search, details, notes, manual categories |
| `backend/src/finance_overview/categories.py` | Categories API: two levels, editing, moving, deletion with a replacement, merging |
| `backend/src/finance_overview/category_merging.py` | Merges one category into another after a preview with a token |
| `backend/src/finance_overview/rules.py` | Rules API: list, edit, order, preview |
| `backend/src/finance_overview/rule_matching.py` | Rule conditions and which rule matches, no database |
| `backend/src/finance_overview/category_suggestions.py` | Category suggestions API: settings of the local model, the run in the background, its suggestions |
| `backend/src/finance_overview/suggestion_prompt.py` | What the local model is asked: grouping by payee, redaction, labels, the text, no database |
| `backend/src/finance_overview/local_model_client.py` | The bounded requests to Ollama on this computer, no database |
| `backend/src/finance_overview/categorizing.py` | Applies contract categories and rules, manual assignment, category replacement |
| `backend/src/finance_overview/transfers.py` | Transfers API: list, search for pairs, link, unlink, reject |
| `backend/src/finance_overview/transfer_matching.py` | Which candidate pairs are transfers and how sure that is, no database |
| `backend/src/finance_overview/transferring.py` | Candidate search, linking, unlinking, and cleanup in the database |
| `backend/src/finance_overview/recurring.py` | Recurring payments API: suggestions, confirm, reject, end, merge, take back |
| `backend/src/finance_overview/recurrence.py` | Which payments form a series, costs, next payment, price changes, and missed payments, no database |
| `backend/src/finance_overview/recurring_series.py` | Suggestions, decisions, and joining of later payments in the database |
| `backend/src/finance_overview/contracts.py` | Contracts API: terms, linked series, price comparison, lead time |
| `backend/src/finance_overview/contract_terms.py` | Term ends, notice deadlines, renewals, and their derivation, no database |
| `backend/src/finance_overview/securities.py` | Holdings API: quantity, invested money, and value per security |
| `backend/src/finance_overview/security_isins.py` | The ISIN that the user enters for a WKN: check and API |
| `backend/src/finance_overview/security_prices.py` | Market prices API: settings, key in the keyring, the fetch on request and once a day |
| `backend/src/finance_overview/price_client.py` | The bounded, read-only requests to EODHD and the choice of a listing, no database |
| `backend/src/finance_overview/building_savings.py` | Building savings API: the terms of the contract and the balance computed from the transactions |
| `backend/src/finance_overview/holding_math.py` | Quantity, invested money, and market value of one position, exact, no database |
| `backend/src/finance_overview/backups.py` | Backup API: download an encrypted backup, and set up and start automatic ones |
| `backend/src/finance_overview/automatic_backups.py` | Automatic backups: settings, passphrase in the keyring, due and stale runs, writing with check and rotation, and the record of the runs |
| `backend/src/finance_overview/paperless.py` | Paperless API: settings, token in the keyring, connection test |
| `backend/src/finance_overview/paperless_client.py` | Paperless addresses and the bounded, read-only requests, no database |
| `backend/src/finance_overview/documents.py` | Document links API: link Paperless documents to transactions, series, and contracts, list them with their snapshot, remove them |
| `backend/src/finance_overview/document_links.py` | Document links in the database: counts per target, series that an undo would take with their links, correspondents remembered for a counterparty |
| `backend/src/finance_overview/receipt_suggestions.py` | Receipt suggestions API: search Paperless around a transaction's date, check and rank the results, reject a suggestion |
| `backend/src/finance_overview/contract_documents.py` | Contract documents API: suggest a contract's documents by provider and name, and the fields a linked one states; saves nothing |
| `backend/src/finance_overview/contract_extraction.py` | Rules that read contract fields from a document's text without database or network: labelled values with their passage, missing and ambiguous fields, OCR digits, a bounded text |
| `backend/src/finance_overview/receipt_matching.py` | Rules for receipt suggestions without database or network: amounts in German and English notation, names, the window, the ranking |
| `backend/src/finance_overview/dashboard.py` | Dashboard API: monthly figures, category matrix, and gaps per currency |
| `backend/src/finance_overview/net_worth.py` | Net worth API: the latest value of every account and the history of their total per currency |
| `backend/src/finance_overview/transaction_search.py` | Filters, search, sorting, and totals of the transaction list |
| `backend/src/finance_overview/csv_profiles.py` | API of the CSV profiles and the look into a CSV file |
| `backend/src/finance_overview/profile_store.py` | Reads the saved CSV profiles |
| `backend/src/finance_overview/statement_files.py` | Chooses the parser and the CSV profile of an upload |
| `backend/src/finance_overview/uploads.py` | Files in requests, and refusals of unreadable ones |
| `backend/src/finance_overview/importing.py` | Preview, confirmation, and undo of imports |
| `backend/src/finance_overview/matching.py` | Duplicate detection, independent of the file format, no database |
| `backend/src/finance_overview/balances.py` | Balance check of a report |
| `backend/src/finance_overview/coverage.py` | Covered periods and gaps per account, and confirming days of a gap as empty |
| `backend/src/finance_overview/request_size.py` | Upper bound for request bodies |
| `backend/src/finance_overview/demo.py` | Generator for invented demo data |
| `backend/src/finance_overview/dev.py` | API for development with live reload, demo data only |
| `backend/src/finance_overview/config.py` | Host names, ports, and import limits |
| `scripts/start.sh` | Double-click start: rebuilds an outdated frontend, then runs the launcher |
| `scripts/install_launcher.sh` | Creates the desktop and menu entries |
| `frontend/src/api/` | API client; validates every response |
| `frontend/src/imports/` | The import page: files, previews, accounts with their gaps and periods confirmed as empty, and earlier imports |
| `frontend/src/transactions/` | The transaction list and the inbox: filters, totals, details, notes, and category assignment (per row, in bulk, and in the details); after a choice by hand in a row it offers the matching rule |
| `frontend/src/recurring/` | The recurring payments page: totals, suggestions with their payments, confirmed series, cancellation candidates, and rejected ones, the last two collapsible; a confirmed series without a contract opens the contract form prefilled |
| `frontend/src/contracts/` | The contracts page: contracts with their dates and derivation, the form, the lead time, the calendar export (`calendar.ts`), and the dialog that takes over values of a contract document (`documentFields.ts`) |
| `frontend/src/securities/` | The securities page: holdings per securities account |
| `frontend/src/accounts/` | The accounts page: imports and transactions per account, editing name and type, and deleting after a preview |
| `frontend/src/buildingSavings/` | The building savings page: computed balance and terms per account, and the dialog for the terms |
| `frontend/src/dashboard/` | The dashboard (net worth, monthly figures, charts drawn as inline SVG, gaps) and the page by category |
| `frontend/src/transfers/` | The transfers page: suggestions, linked transfers |
| `frontend/src/paging/` | The pager of the paged lists and the page size each list remembers |
| `frontend/src/settings/` | The settings page: the Paperless connection with its test, what receipt suggestions exclude and how far they look, and which tags and document types mark contract documents |
| `frontend/src/documents/` | The linked Paperless documents of a transaction, series, or contract, with linking by number and removing, the receipts suggested for a transaction, and the documents suggested for a contract |
| `frontend/src/backup/` | The backup page: passphrase, download, automatic backups with their status, and how to restore |
| `frontend/src/categories/` | Categories (with moving and merging), rules (collapsible), the rule preview, and the suggestions of the local model in the inbox |
| `frontend/src/i18n/` | Translation layer, German by default |
| `scripts/check_tracked_files.py` | Privacy guard |

## Data flow

Built up to securities accounts. camt.052, CSV, and broker files share
everything after the parser.

```text
file -> parser (per format, no database) -> normalization -> matching
     -> preview and confirmation -> encrypted database -> rules, transfers, recurring series -> API -> UI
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
| `accounts` | Name and type: `checking`, `savings` (a Tagesgeldkonto, migration 0027), `credit_card`, `settlement`, `securities`, `building_savings` (migration 0021). Both migrations rebuild the table; reverting one turns accounts of its type into settlement accounts |
| `building_savings_terms` | The terms of a building savings account (migration 0021), all optional: contract sum (minor units and currency, both or neither, positive), tariff, start of the contract, credit interest rate in percent and the rating figure (exact decimals as text), and the day of the rating figure (set with it). Goes with its account. No balance is stored. |
| `empty_periods` | Days of an account that the user confirmed had no transactions (migration 0022): first and last day (both included, in order) and the time of the confirmation (UTC). Goes with its account. |
| `import_batches` | Import origin: account, source name and format, import time (UTC), the IBAN that the file named, first and last day that the import covers |
| `transactions` | Account, import batch and position in the source, status (`booked`, `pending`), amount, reversal flag, booking and value date, purchase date, original amount and currency (credit cards only), kind, symbol, security name, quantity, price, and the cost that the user entered for a transfer of securities (migration 0025) (securities accounts only), counterparty name and IBAN, purpose, end-to-end, mandate, creditor, and bank references, personal note, time of the last manual change |
| `transaction_sightings` | A later import that holds an existing transaction: import batch, position, and how that file stated amount, dates, counterparty, purpose, and references |
| `categories` | Name, optional parent, and whether it needs proof (`needs_proof`, migration 0020, false for every category until the user ticks it); only two levels. A default set in German comes with the sixth migration; the fourteenth adds `Einkommen › Zinsen/Dividenden`, `Drogerie`, `Tiere`, and `Anlage` with `Bausparvertrag`, `Aktien/ETFs`, and `Kinder` unless a category of that name exists on that level. The fifteenth renames the top-level `Freizeit` to `Reisen und Ausflüge` unless that name is taken, and adds the top-level `Handy und Internet`, `Kleidung`, `Gebrauchsgegenstände`, and `Spende` unless they exist; reverting it keeps all categories and names. The sixteenth adds the categories of the fourteenth where they are missing, for databases that reached 0014 through an earlier draft of it. The seventeenth names the top-level `Reisen und Ausflüge` `Freizeit` again and renames its subcategory `Reisen` to `Reisen und Ausflüge`, each only while the new name is free on that level, and adds `Tagesgeld` and `Gebühren` below `Anlage` and the top-level `Steuern` unless they exist. |
| `rules` | Position, enabled flag, target category, and the conditions as JSON |
| `category_assignments` | One row per categorized transaction: category, source (`manual`, `rule`, or `contract` since migration 0014), and the rule for rule assignments. Reverting 0014 keeps contract assignments as manual ones. |
| `transfers` | A transfer between own accounts: source (`auto` or `manual`) and `size` (2, or 1 if the other account is not imported) |
| `transfer_members` | The transactions of a transfer. The primary key is the transaction, so it belongs to at most one transfer. |
| `transfer_rejections` | Pairs (lower ID first) that the user said are no transfer |
| `recurring_series` | A decision about a series of payments: status (`confirmed`, `rejected`), interval, currency, and whether the user ended it (migration 0010) |
| `recurring_members` | The transactions of a series. The primary key is the transaction, so it belongs to at most one series. |
| `contracts` | A contract: name, provider, contract number, category, start, minimum term, renewal (`none`, `fixed`, `indefinite`) and its period, notice period (each a count and a unit), price and currency, payment interval, the user's own end and deadline, status (`active`, `cancelled`, `ended`), and the day of notice (migration 0013) |
| `contract_series` | The recurring series that pay for a contract. The primary key is the series, so it pays for one contract at most. |
| `document_links` | A Paperless document linked to exactly one transaction, recurring series, or contract (migration 0018): the document ID, the kind (`receipt`, `contract`, `other`), when the user confirmed it (UTC), and a snapshot of the title, document date, and original checksum. A document is linked to a target once; it may be linked to several targets. Removing the target removes its links. |
| `document_rejections` | A suggested Paperless document that the user rejected for one transaction (migration 0019): the document ID and when (UTC). It is never suggested for that transaction again. One per document and transaction; removing the transaction removes it. |
| `proof_exemptions` | A transaction that the user said needs no proof (migration 0020): the reason (at most 200 characters, not empty) and when (UTC). One per transaction; removing the transaction removes it. |
| `correspondent_pairs` | A Paperless correspondent confirmed for a counterparty by linking a document to a transaction (migration 0019): the counterparty in its normalized form (see receipt suggestions), the correspondent ID, and when (UTC). One per pair; such pairs rank later suggestions higher. |
| `security_isins` | The ISIN that the user entered for a security known by its WKN (migration 0026). It belongs to the security, not to an account or import, and stays when those are deleted |
| `security_prices` | The closing price of a security (ISIN) in one currency on one trading day (migration 0023), with its exchange, the currency it was converted from (migration 0024, null if it was not), and when it was fetched (UTC). It belongs to the security, not to an account or import, and stays when those are deleted |
| `settings` | Settings of the user as key and value: the lead time of contract deadlines, whether prices are fetched and how the last fetch went, the Paperless settings, including those of receipt suggestions, and the minimum amount of the list without proof |
| `csv_profiles` | A CSV or spreadsheet profile that the user set up: name and definition as JSON (sheet or delimiter and encoding, column names, and formats; no data from files) |

- Every transaction belongs to one import batch, and both to the same account.
- Pending transactions that a later import of the account replaced stay stored.
  Every query for transactions must filter with
  `storage.models.current_transactions()`, and totals additionally count booked
  ones only.
- Accounts and import batches that have transactions cannot be deleted.
- Parser notices are shown in the preview and not stored. Of the balances, only the closing balance that an import states is kept, in the three `closing_balance_*` columns of its batch (migration 0008; imports from before it have none), so that the dashboard can show it.
- Identical transactions are allowed; duplicates are a matter of the import.
- Only pending transactions may lack a booking date.
- Details that a bank does not state are `NULL`.
- The purchase date and the original amount and currency of a credit card transaction are three columns of `transactions` (migration 0009; earlier transactions have none). The amount and currency are set both or neither. They are display details: only `amount` and `currency` count towards totals, matching, and transfers.
- The kind, symbol (an ISIN, or a ticker for assets that have none, such as a cryptocurrency), security name, quantity, and price of a securities transaction are five columns of `transactions` (migration 0011, the symbol was renamed from `isin` by 0012; earlier transactions have none, and no check constraint exists because adding one would rebuild a referenced table). Quantity and price are exact decimals stored as plain text, never floats; the quantity is signed (what the holding gains or loses). Only `amount` and `currency` count towards totals.
- Accounts have no currency of their own: each transaction states its currency.

### Categories and rules

- A transaction without a row in `category_assignments` is uncategorized.
- Precedence: a **manual** assignment, then the category of the **contract**
  that the transaction's series pays for, then the **first enabled rule** in
  order, otherwise uncategorized. The automatic step only creates, changes, or
  removes assignments with the source `contract` or `rule`; it never touches a
  manual one.
- The automatic step runs again after every change of a rule or its order,
  after deleting a rule, when an import is confirmed (in the same database
  transaction, after the series took in the new payments) or undone, when a
  contract is created, changed, or deleted, and when series take in payments,
  are merged, or taken back. Running it twice gives the same result.
- Categorizing a transaction by hand (alone or in bulk) gives a contract that
  its series pays for the same category if the contract has none; the other
  payments then follow the contract. A contract's own category is never
  overwritten by a single payment.
- A rule holds up to 10 conditions that must all hold: counterparty or purpose
  (contains, equals, starts with), counterparty IBAN or creditor ID (the same,
  ignoring spaces), the size of the amount in one currency (without sign),
  income or expense, and account. There are no regular expressions. Text is
  compared without regard to case after Unicode normalization, as in searches;
  an umlaut is not equal to its transliteration.
- A rule started from a transaction (in its details, or offered after a choice
  by hand in the list) matches its counterparty, or else the first line of its
  purpose. For a purchase through a payment service such as PayPal it also
  requires the merchant in the purpose: the service is the counterparty of
  every purchase. Transactions carry that merchant as `merchant`, found as for
  recurring payments (see below).
- Setting a category by hand also sets `changed_manually_at`, so undoing the
  import asks first. Choosing no category gives the transaction back to the
  rules.
- A rule preview (`POST /api/rules/preview`) simulates the proposed rule in its
  place (a new one goes last) and lists current transactions whose automatic
  category would change, plus how many matches stay as they are because they
  were decided by hand. Payments of a categorized contract do not change. It
  stores nothing.
- Deleting a category needs a replacement: its transactions and rules, and
  those of its subcategories, move there and the subcategories are deleted.
- Moving a category (`POST /api/categories/{id}/move` with `parent_id`, null for
  the top level) keeps its transactions, rules, and contracts. As there are only
  two levels, the subcategories of a moved top-level category end up beside it
  below the new parent; `PATCH` still refuses that (`409` `category_too_deep`).
  A name that is taken there refuses the whole move (`409`
  `category_name_taken`). In the page, dragging a category onto another one opens
  the same dialog as **Verschieben**, which names the subcategories that move
  along and the categories that no longer need proof. Each level stays sorted by
  name.
- Merging a category into a target (`GET /api/categories/{id}/merge?target_id=`
  for the preview, `POST /api/categories/{id}/merge` with `target_id` and the
  preview's `token`) keeps the target with its name, parent, and proof
  setting and removes the source. Its transactions, rules (in their place),
  and contracts get the target; assignments keep their source, so manual
  decisions stay manual. Its subcategories move under the target, and one
  whose name the target already has (compared as in searches) joins that
  subcategory the same way. A source with subcategories cannot go into a
  subcategory (`409` `category_too_deep`); the source itself or one of its
  subcategories is no target (`409` `invalid_merge_target`). The preview counts
  transactions, manual ones, rules, and contracts, names the moved and joined
  subcategories, and says whether a category that needs proof ends up in one
  that does not. The merge runs in one database transaction and is refused
  with `409` `category_changed` if anything the preview covers changed since.
- Only categories and subcategories are edited; the default set is just
  a starting point.
- Where a transaction or a contract gets its category (a row, bulk
  assignment, the details, a contract, a rule), a top-level category with
  subcategories is not offered, so that a choice is as specific as possible;
  one that is already chosen stays visible. Filters, the category manager, and
  the dashboard still show every top-level category. The API accepts any
  category.

### Category suggestions

Optional and off by default: a language model in Ollama on this computer
suggests categories for the transactions in the inbox.

- **Settings**: `local_model` in the `settings` table (switched on or not, and
  the name of the model; `qwen3.5:4b` unless changed).
- **Connection** (`local_model_client`): always `127.0.0.1:11434`, not
  configurable, no redirects, no proxy, no retries, answers of at most 1 MiB. A
  question may take up to 300 seconds, since a computer without a graphics card
  answers slowly. Before a run, the app asks which models are installed and
  refuses one that is missing or that Ollama passes on to its cloud (a name that
  ends in `cloud`, or a stated remote host or model). The app does not start
  Ollama.
- **What is sent**: the direction, the payee (at most 80 characters), its newest
  purpose (at most 140), and the names of the categories; never amounts, dates,
  or accounts. IBANs and words with more than four digits are taken out. For a
  purchase through a payment service only the merchant is sent.
- **Questions**: booked transactions without a category, without transfers and
  trades, grouped by payee and direction, the most frequent payees first, five
  per question. The model can only answer with a category that may be assigned or
  with `unklar`; every answer is checked again.
- **Run**: one at a time, in a thread. Cancelling takes effect after the running
  question. An error ends the run; what was answered before is kept.
- **Suggestions** live in memory only and are gone when the app ends. They are
  joined with the current uncategorized transactions on every request, so one
  disappears once its transactions have a category. Rejected and unclear payees
  are not asked again until the model or the categories change or the app
  restarts.
- **Confirming** is the ordinary assignment by hand of all transactions of the
  payee, or a rule started from the newest one. The app never does it itself.

### Transfers

A transfer between own accounts is neither income nor expense.

- **Candidates:** two booked, current transactions in different accounts (of a securities account only deposits and withdrawals), the
  same currency, opposite non-zero amounts, booking dates at most
  `config.TRANSFER_WINDOW_DAYS` (5) apart, neither in a transfer.
- **IBAN evidence** (account IBANs come from the imports): a side *names* the
  other if its counterparty IBAN equals the other account's IBAN (ignoring
  spaces and case). A pair needs at least one side that names the other, and
  none that states a different IBAN. Without evidence nothing is suggested,
  with two exceptions; the user can still link by hand. Both are suggested as
  **unconfirmed**, unless an IBAN names another own account:
  - A credit card has no IBAN: money that leaves another account and arrives on
    a credit card account for the same amount in the window (a settlement, also a
    partial one).
  - An account whose imports never stated its IBAN, such as a building savings
    account filled from a hand-written CSV, cannot be named by the other side.
    A pair with it is suggested in both directions, but only if no pair with IBAN
    evidence explains one of the two transactions, so it never makes a certain
    pair ambiguous.
- **Certain:** both sides name each other and neither transaction is in any
  other candidate pair (rejected pairs still count as competitors, so rejecting
  one pair never promotes another). Only certain pairs are linked
  automatically: when an import is confirmed (same database transaction) and by
  `POST /api/transfers/detect`, which the transfers page calls on opening.
- **Ambiguous** (competing candidates, for example equal amounts on one day) and
  **unconfirmed** (at most one side names the other) pairs are suggestions. The
  user links or rejects them. After a decision the identical rest may become
  certain.
- **By hand:** link a pair (the amounts must be opposite and equal, in two
  accounts, both booked) or one transaction whose other account is not
  imported (`size` 1). Linking replaces an earlier rejection of that pair.
  Unlinking a pair rejects it, so it is not found again. Manual changes set
  `changed_manually_at`; the app's own links do not.
- **Effect:** transfers are left out of the totals, of the `income` and
  `expense` filters, and of the inbox. `transfer_count` says how many booked
  transfers a search matched.
- **Undo:** if a transaction goes away, a transfer with fewer transactions
  than `size` is removed with its links; the remaining side counts as income or
  expense again and can be found again after a new import. Rejections of
  removed transactions go too. Pending transactions are never linked.
- Importing the same data again keeps the transaction IDs, so links stay.

### Recurring payments

A recurring payment is an expense that is booked and not a transfer between own
accounts. Pending transactions, income, transfers, and asset movements (such as
savings plan purchases) never count.

- **Grouping:** a purchase through a payment service such as PayPal, whose
  purpose names the merchant after „Ihr Einkauf bei“, is grouped by that
  merchant (the phrase and where the name ends are in `config.py`). The
  service debits every purchase with one mandate and its own name, so neither
  tells a subscription from a purchase; a merchant group is compared like a
  counterparty group, with stable amounts. Otherwise by creditor ID and
  mandate reference together (one mandate is one contract, whatever the amount
  or the printed name), otherwise by the counterparty name (compared without
  regard to case and white space). A payment that names none of these is
  never suggested. A series is named by its latest merchant, else its latest
  counterparty. Currencies are never mixed: a
  group is always one currency, and totals are given per currency.
- **Intervals** (`config.py` and `recurrence.py`): weekly (7 days, ±3),
  monthly (30, ±5), quarterly (91, ±8), yearly (365, ±10). This covers
  weekends, shifted booking days, and month ends. Up to 3 missing periods in a
  row (a pause) do not end a series.
- **Series:** payments are chained in date order. Within a counterparty or
  merchant group, a payment continues a chain if its gap fits the interval and
  its amount is
  within 30 % of the previous one and keeps the whole chain in one 30 % band, so
  that price changes are tolerated but weekly shopping with random amounts
  does not drift into a series. A mandate group accepts any amount. Several
  contracts of one provider stay apart by their amounts or mandates; identical
  purchases on the same days count as one. A series needs 3 payments (4 weekly;
  2 for a yearly one with a mandate). A counterparty or merchant chain is dropped if it
  skips as many periods as it has payments, or if the payee is paid far more
  often than the chain explains.
- **Suggestions** are computed on every request and not stored. Each one lists
  the payments that led to it, how they were grouped, and the figures below.
- **Decisions:** the user confirms or rejects a suggestion, or confirms any
  set of at least two payments that follow an interval. Both are stored
  (`recurring_series`) and own their transactions, so no heuristic moves them.
  They set `changed_manually_at`, so undoing an import asks first. A decision
  also takes in later payments of the same payee (same group key as a member,
  same currency) that continue it, also older ones that arrive by a later
  import. This happens when an import is confirmed and on
  `POST /api/recurring/detect`. A rejected series therefore does not come back
  with new payments; taking the decision back (`DELETE`) frees its payments
  and they may be suggested again.
- **Other actions:** end or resume a confirmed series (`PATCH`); merge a
  confirmed series of the same currency into another, for example after a
  provider change (`POST .../merge`).
- **Figures** (confirmed series, from the latest payment): current amount, cost
  per year (amount times payments per year) and per month (a twelfth, rounded
  half away from zero, in integers), next expected payment (one period after
  the latest, month ends clamped), price changes between consecutive payments,
  and missed payments: expected dates that are overdue by more than the
  tolerance of the interval. Ended series expect nothing.
- **Cancellation candidates** are active confirmed series with a stated reason:
  `price_increase` (the latest change was an increase within the last 365 days),
  `missed` (overdue payments, perhaps cancelled already), or
  `several_contracts` (more than one active series for one counterparty in one
  currency). The app never cancels anything.
- If every transaction of a series goes away (undo), the series is removed. A
  transaction that becomes a transfer or is no longer booked leaves the shown
  series without being deleted from it.
- **Page:** the sections of confirmed and rejected series can be collapsed;
  their headings show the number of entries. Suggestions that still need a
  decision always stay open. Whether a section is collapsed is kept in the
  browser storage of this browser (`CollapsibleSection.tsx`, shared with the
  rules on the categories page); it holds only the page and section name and
  its state, never payment data.

### Contracts

A contract holds what the user knows about it; the dates are computed on every
request (`contract_terms.py`) and never stored. They are an aid based on the
entered terms, not legal advice, and nothing is ever sent to a provider.

- **Term ends** follow §§ 187, 188 BGB: a term that starts on a day ends on the
  day before the corresponding day of its last month, or on the last day of
  that month if it has no such day. So 1 January plus 24 months ends on
  31 December, 31 January plus one month on 28 (or 29) February, and 29
  February plus a year on 28 February. Days and weeks are counted as days.
- **Renewals** (`fixed`) are counted from the start, together with the minimum
  term, if both are in months or years, or both in days or weeks; so month ends
  do not drift. Otherwise each renewal starts the day after the previous term.
- **Deadline:** the latest day on which notice may arrive so that the notice
  period, counted forward the same way, ends by the term end. Three months to
  31 December gives 30 September; one month to 28 February gives 31 January,
  because notice on any later day of January also ends on the last day of
  February. The deadline day itself is still in time.
- **Next possible end:** the first term end whose deadline is today or later. A
  passed deadline moves the contract to the next term and stays visible as
  `missed` until the end it would have reached has passed.
- **`none`:** the contract ends with its minimum term; no notice is needed.
  **`indefinite`:** before the minimum term ends there is a deadline as for
  `fixed`; afterwards notice is possible any day, and the end is today plus the
  notice period, without a deadline.
- **The user's own dates:** an own end replaces start and minimum term, and
  later renewals count from the day after it. An own deadline applies to that
  end only; later terms use the notice period.
- **Missing terms** (start and minimum term unless there is an own end, the
  renewal, its period for `fixed`, the notice period for `fixed` and
  `indefinite`, and the day of notice for a cancelled contract) are listed in
  `missing`, and the contract gets no dates at all.
- **Cancelled:** the end is the first term end whose deadline is on or after the
  day of notice (for `indefinite` after the minimum term: that day plus the
  notice period). It has no deadline and is never due. **Ended:** no dates.
- **Bounds** (`config.py`): dates from 1900 to 2199, each term and notice
  period up to 100 years. Daily renewals over a long time are skipped ahead
  instead of being walked one by one.
- **Lead time:** the number of days (0 to 365, default 30, stored in
  `settings`) within which an active contract's deadline is `due_soon`.
- **Payments:** a contract may link confirmed recurring series, each to one
  contract only. A decision is never changed in place: a confirmed series
  stays confirmed, and its payments cannot be rejected while it owns them
  (`already_in_series`). The link therefore ends only when the series itself
  goes away, and the user always sees that first:
  - Taking the series back (`DELETE`) removes the link. Each series names its
    `contract`, and the recurring page asks before taking back a series that
    pays for one.
  - Undoing an import removes the link of every series that has no payments
    left. The undo preview lists those contracts (`unlinked_contracts`).
  - A confirmed series without a contract offers "Als Vertrag anlegen" on the
    recurring page. It opens the contract form with what the bank data
    contains: the series name as name and provider, the category of the
    latest categorized payment, the latest amount as price (only for money
    that goes out), the currency, the interval, and the link to the series.
    Start, minimum term, renewal, and notice period stay empty, so the saved
    contract is incomplete until the user adds them.

  Merging a series moves its link to the target unless that one already pays
  for a contract. The comparison is per year: the price times the payments per
  year of the interval (`half_yearly` is two) against what the linked active
  series pay. A series in another currency stops the comparison
  (`different_currency`); currencies are never added up.
- **Categories:** a contract's category reaches the payments of its linked
  series (see Categories and rules). When a series is newly linked to a
  contract without a category, the contract takes the category of the
  series' latest categorized payment; a category cleared on purpose stays
  cleared. Deleting a category moves its contracts to the replacement.
  Deleting a contract keeps its series and payments, which fall back to rules.

### Securities accounts

An account of type `securities` takes the export of a broker. Everything after
the parser is shared with the other formats.

- **Kinds:** `buy`, `sell`, `savings_plan` (a buy), `dividend`, `interest`,
  `deposit`, `withdrawal`, `fee`, `tax`, and `transfer_in` and `transfer_out`:
  securities that arrive or leave without money, such as from another bank.
- **Income and expense:** buys, sells, savings plans, transfers of securities, deposits, and withdrawals
  move assets and are neither income nor expense; the totals, the `income` and
  `expense` filters, the inbox, the dashboard, and recurring payments leave
  them out (`asset_movement_count` in a search says how many matching ones were
  left out). Dividends and interest are income. Fees and taxes are expenses
  (taxes refunded count as income, like any refund). Pending transactions
  never count; broker rows are always booked.
- **Deposits and withdrawals** are suggested as transfers to the payment on the
  checking account (the counterparty IBAN of the row is the evidence). An export
  that does not state the account's own IBAN gives no certain pair, so the user
  confirms the link on the transfers page; until then the checking side is an
  expense, while the securities side never counts. Trades are never candidates.
- **Holdings** (`GET /api/securities/holdings`): booked trades with a symbol,
  per account, symbol, and currency (currencies are never mixed). Quantity is the
  exact sum of the signed quantities. The invested money is the cost of what is
  left by average cost: a purchase adds the cash paid; a sale removes the share
  of the cost that its quantity is of what was held, computed with exact
  fractions and rounded once, half away from zero. `bought_minor` and
  `sold_minor` are the cash of purchases and of sales. `realized_minor` is the
  proceeds of the sales minus the average cost of the shares that they sold (a
  loss is negative), exact and rounded once; of a sale that sells more than was
  held, only the part that the holding covers counts. Fees and taxes are
  transactions of their own and are not in it, a reversed sale does not change
  it, and it says nothing about what is still held, which is the
  `gain_minor` of a [market price](#market-prices). Within one day
  purchases come before sales. More sold than imported gives a negative
  quantity and `incomplete`: the history starts too late, and nothing is
  hidden. There are no performance or tax reports.
- **Transfers of securities** change the quantity, but are neither bought nor
  sold cash. One that leaves takes its share of the cost along and realizes
  nothing, also if the securities became worthless. No export states what those
  that arrive had cost, so the user enters the total in the transaction details
  (`PUT /api/transactions/{id}/cost`, kept as `cost_minor`). Later imports leave
  it alone, and undoing the import asks first. Until then `cost_missing` is
  true, the invested money is too low, the realized result may be wrong, and there is no
  `gain_minor`. A cost of zero is a known one.
- **Reversal:** a trade whose cash goes the wrong way for its type (a purchase
  that pays out money) has the reversal flag, and its quantity undoes the
  earlier trade: the quantity, cost, and the bought or sold cash go back.
- **Undo and repeated imports** work as for other formats: every part of a row
  has its own bank reference, and identical rows without one survive per
  occurrence.

### Building savings accounts

An account of type `building_savings` stands for a Bausparvertrag, which the
user treats as an account. The building society offers PDF statements only, so
the user writes a CSV or spreadsheet by hand and reads it with a profile; no
parser of its own exists. Everything after the parser is shared.

- **Income and expense:** as on a checking or settlement account. Interest is
  income, fees are expenses, and deposits from the checking account are
  transfers once linked, so they are neither.
- **Terms** (`GET /api/building-savings`, `PUT /api/building-savings/{id}`):
  the PUT states all terms at once; a term left out is cleared, and an empty
  tariff counts as none. The contract sum is read exactly and must be positive
  (`invalid_contract_sum`). The rate is a decimal from 0 to 100 with at most four
  places, the rating figure one from 0 with at most six, each with a point; the
  rating figure needs its day and the other way round. Another account type is
  refused (`409` `account_type_mismatch`).
- **Balance:** the sum of the booked, current transactions per currency, never
  across currencies, with the day of the last booking. Pending entries never
  count, and undoing an import changes it. It is right only if the imports
  reach back to the start of the contract, which the page says.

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

Migrations run without enforcing foreign keys, because SQLite changes a check
only by rebuilding the table, and dropping the old `accounts` table would
otherwise break the rows that refer to it. `storage.schema` switches the
enforcement off on the driver connection before the transaction begins (the
pragma has no effect inside one), runs `PRAGMA foreign_key_check` before the
commit, fails the whole migration if any reference is broken, and switches the
enforcement on again before the connection returns to the pool. An `ON DELETE`
action therefore does not run inside a migration; a migration deletes
dependent rows itself.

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
| One XML or CSV file | 10 MiB |
| ZIP archive | 10 MiB, unpacked 50 MiB |
| Files in an archive | 1000 |
| XML elements per file | 500,000, nested at most 50 deep |
| CSV file | 100,000 rows, 200 columns |

XML files with a document type definition are refused, so they cannot declare
entities. Archives are unpacked in memory only; they may hold stored or deflated
`.xml` files and folders, without encryption.

### camt.052

`parsers.camt052.parse_camt052` accepts one XML file or a ZIP archive, in the
message versions `camt.052.001.02` and `camt.052.001.08`.

| Topic | Behavior |
| --- | --- |
| Status | `BOOK` is booked, `PDNG` pending. Other values, including `INFO`, fail the file. |
| Report period | `FrToDt`, if stated; the days as written. A missing end, an invalid date, or an end before the start fails the file. |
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

### CSV

`parsers.csv_statement.parse_csv` reads one file as a `CsvProfile`
(`parsers/csv_profile.py`) describes it. A profile is data only:

| Setting | Values |
| --- | --- |
| Delimiter | `;`, `,`, tab, `\|` |
| Encoding | UTF-8 (with or without byte order mark), UTF-16 with byte order mark, Windows-1252, ISO 8859-15 |
| Header | The complete header row |
| Date format | `DD.MM.YYYY`, `DD.MM.YY` (years 20xx), `YYYY-MM-DD`, `DD/MM/YYYY`, `MM/DD/YYYY` |
| Decimal separator | `,` with `.` as grouping, or `.` with `,` |
| Amount | One signed column (optionally positive means outgoing), an amount with an indicator column, or separate debit and credit columns |
| Currency | A column of ISO codes, or one fixed code |
| Status | Optional: a column with the values for booked and pending. If it is the booking date column, only the pending value is set (such as `offen`), and every other cell must be a booking date. A pending row then has no value date unless its cell holds a date, because such exports write placeholders like `--` there. |
| End of the rows | Optional: the rows end at the first blank row after the header, for exports with further tables or summaries below |
| Columns | Booking date, and optionally value date, counterparty name and IBAN, purpose (several columns become lines), references, creditor ID, and the IBAN of the own account |
| Credit card | Optionally the purchase date, and a column each for the original amount and its currency (both or neither; only with one signed amount column, stated like the booked amount) |
| Spreadsheet | A profile with a `sheet` instead of delimiter and encoding, see below |

The app ships no profiles of particular banks.

| Topic | Behavior |
| --- | --- |
| Detection | A profile matches if one of the first 100 rows equals its header: same names in the same order, ignoring surrounding spaces. Without a chosen profile exactly one must match. |
| Preamble | Rows before the header are ignored |
| Rows | Every later row must have as many columns as the header, so summary rows at the end fail the file. Rows without any content are skipped, unless the profile ends the rows at the first blank row; then everything below it is ignored. |
| Ambiguity | A header that appears twice, or a used column name that appears twice, fails the file. So does an amount with a sign that contradicts its direction, or with both debit and credit. |
| Amounts | Digits, correctly placed grouping, and one sign before or after. Currency symbols and spaces inside are refused, as are more than two decimal places (three for currencies that have three) and digits other than zero beyond the precision of the currency. |
| Dates | Exactly the format of the profile. Dots allow one digit for day and month; slashes do not. |
| Encoding | Invalid bytes and control characters fail the file. Valid UTF-8 with characters beyond ASCII is refused for the single-byte encodings, which would silently turn it into other text. |
| Errors | The line on which the row starts and the number of the column, both counted from one |
| Counterparty IBAN | Left out if the cell holds something else, such as an account number |
| Own IBAN | Rows are grouped by it into one report each; the column must hold IBANs |
| Balances, period, reversals | Not read |
| Credit card rows | A row without original amount and currency has none. An original amount without a supported currency fails the file. The amount never counts towards totals; only the booked amount does. |

### Spreadsheets

`parsers.xlsx_statement` reads one sheet of an `.xlsx` file with a profile that
names the `sheet` and has neither delimiter nor encoding. It turns the sheet into
rows of text and hands them to the same row reader as CSV, so a profile means
the same for both and errors name the row and the column. The `.xls`, `.xlsm`,
PDF, and ODS formats are not read.

| Topic | Behavior |
| --- | --- |
| Package | A ZIP archive in memory. The whole directory is checked (encryption, compression, sizes, member count) with the archive limits; only the workbook, its relations, the shared strings, the styles, and the worksheets are unpacked. Nothing is written to disk. |
| XML | Read with expat. Document type definitions are refused, so no entity can be declared. The element and depth limits apply. Elements of other namespaces are ignored. |
| Cells | Text, shared and inline strings, and numbers are read as stored; formulas are never evaluated. A number becomes plain decimal text with the decimal separator of the profile, so no float is involved. A cell with a date format becomes a date in the date format of the profile. Booleans and error cells fail the file. |
| Rows | Like CSV: rows before the header are ignored, short rows are padded with empty cells (sheets omit trailing ones), longer ones fail the file. Row and column limits are those of CSV. |
| Detection | A profile matches if the sheet it names exists and one of the first 100 rows equals its header. A `.xlsx` file only matches spreadsheet profiles and a `.csv` file only CSV profiles. |
| Errors | The row (as `line`) and the column, counted from one. `invalid_spreadsheet` is a broken structure or a cell that cannot be read; `sheet_not_found` a profile for another workbook. |

### Broker CSV

`parsers.broker_csv.parse_broker_csv` reads the export of a broker with a profile
that ships with the app (`BrokerProfile`: header, encoding, delimiter, date
format, and the values of the type column). It is the only kind of profile that the app ships, because a broker's
export is fixed and its header contains no private data. Profiles are added one
at a time from the header of a real export (never from real rows). The table
describes Trade Republic; comdirect and Bitstamp differ as listed below it.

| Topic | Behavior |
| --- | --- |
| Detection | The first 100 rows hold exactly the header of the profile. A broker profile and a saved profile that both match are not decided between: the user has to choose a saved one (`several_profiles`). |
| Format | UTF-8 (with or without byte order mark), comma, dates as `YYYY-MM-DD`, decimals with a point |
| Types | Each value of the type column maps to a kind. An unknown or empty value fails the file (`unknown_transaction_type`, with line and column); nothing is skipped. |
| Rows | One row gives the transaction itself, and a fee and a tax as separate transactions if they are not zero. They share the date, the security, and the counterparty. Their bank reference is that of the row plus `:fee` or `:tax`. |
| Amount | The cash flow of the row, without fee and tax. Fee and tax are signed cash flows (costs negative). |
| Quantity | Of trades: digits with up to 20 decimals (exports pad with zeros, which do not change the value), not zero, with or without a sign. The cash direction decides the sign of the holding's change, so the sign in the file is not used (exports write the shares of a sale as negative). |
| Direction | A buy normally pays out, a sell receives; deposits, dividends, and interest receive, withdrawals pay out. The opposite direction sets the reversal flag. A trade without cash is refused as ambiguous. |
| Symbol | The `symbol` column, an ISIN or a ticker such as `ETH` (capitals, digits, dots, dashes, up to 20 characters); trades need one, others may have none. |
| Counterparty | The counterparty of the row, else the name of the security. The IBAN is kept if it is one. |
| Account | The export does not name the account, so the user chooses it, and it must be of type `securities` (`account_type_mismatch`). |
| Not read | The time, the asset class, the original amount and currency, the exchange rate, and the merchant category |

The profile of Trade Republic maps `BUY`, `SELL`, `SAVINGS_PLAN_EXECUTED`,
`DIVIDEND` and `DISTRIBUTION` (a fund distribution, kept as a dividend),
`INTEREST_PAYMENT`, `TAX_OPTIMIZATION` (a refunded tax), the deposits
`CUSTOMER_INBOUND`, `CUSTOMER_INPAYMENT`, `TRANSFER_INBOUND`, and
`TRANSFER_INSTANT_INBOUND`, and the withdrawals `CUSTOMER_OUTBOUND`,
`CUSTOMER_OUTBOUND_REQUEST`, `TRANSFER_OUTBOUND`, and `TRANSFER_INSTANT_OUTBOUND`.
Card payments and other types stop the import until a profile knows them. A
request and its execution may both appear as withdrawals; they never count
towards totals or holdings, but the list then shows both.

The profile of comdirect (`comdirect_depot`) reads the export "Umsätze Depot",
one trade or transfer per row:

- **Format:** Windows-1252, semicolon, dates as `DD.MM.YYYY`, amounts and prices
  with a decimal comma, but quantities with a decimal point (`12.145` is a bit
  more than twelve). If the amount is over 100 times quantity times price, the
  point seems to group thousands and the file is refused.
- **Detection:** the first cell with text must say `Umsätze Depot`. The export of the
  settlement account may hold the same table further below; it is still read
  with the user's own CSV profile, which ends at the blank row.
- **Direction:** there is no type column. The sign of the quantity decides:
  positive is a buy, negative a sell. The sign of the amount is not used,
  because purchases are positive there, too. This and the number format come
  from public descriptions of the export, not from the bank's documentation.
  Savings plans are shown as buys, and reversals are not recognized.
- **Amount:** always in euros. The price is kept only if it is in euros as well.
  Fees are not stated, so none are split off.
- **Symbol:** the WKN, since the export has no ISIN. Such holdings get a
  [market price](#market-prices) once the user enters their ISIN, and count at cost
  until then.
- **Transfers:** a row with an amount of zero is a transfer of securities, not a
  trade: `transfer_in` for a positive quantity, `transfer_out` for a negative one.
- **References:** none, so repeated imports are matched by day, amount, and name;
  identical trades survive per occurrence.
- **Cash:** it moves on the settlement account, so these trades leave no cash in
  the [net worth](#net-worth). There the payment is an ordinary transaction, and
  trades are no transfer candidates, so it counts as an expense or income.
- **Refused:** rows with an empty quantity, price, or amount, and anything below
  the table. The trading day (`Geschäftstag`) is checked but not stored.

The profile of Bitstamp (`bitstamp`) reads the transaction export whose header
starts with `ID,Account,Type,Subtype` (the older export has another header and is
not read):

- **Types:** `Market` with the subtype `Buy` or `Sell` is a trade of a coin for
  money. `Deposit` and `Withdrawal`, without a subtype, move money or, if the
  amount is in a coin, are a transfer of securities whose cost the user enters.
  Everything else fails the file, including trades of coins for coins and of
  money for money.
- **Amount:** `Value` for trades, `Amount` for deposits and withdrawals of money.
  The export has no signs; the type decides the direction. The quantity of a
  trade is `Amount`, and the symbol is the ticker in `Amount currency`.
- **Fee:** a transaction of its own, on top of the amount. It is the only number
  that is rounded, half up to the minor unit, because the export states
  fractions of a cent; one that rounds to zero is left out. The cash can
  therefore differ by up to half a cent per row. A fee in the coin that is
  transferred is part of the quantity that leaves.
- **Transfers of coins** are assumed to have the columns of the other rows; no
  example was available. They are kept in euros, since the export names no
  currency, so they do not join a holding that was bought in another one.
- **Date:** the day in UTC as written, so a trade shortly after midnight in
  Germany is booked on the day before.
- **References:** the `ID` of the row. The order ID is not kept, because one order
  may be executed in several rows. Neither is the name of the (sub-)account: all
  rows go to the chosen account.

## Imports

An upload is previewed, then confirmed. The server keeps nothing in between: the
confirmation sends the file again, together with the token of the preview and a
decision for every uncertain entry.

A file whose name ends in `.csv` or `.xlsx` (in any case) is read with a CSV or
spreadsheet profile (a `.csv` file also with a broker profile), every other one as camt.052. The token also covers the profile, so a confirmation with
another one is refused.

### Account

A confirmed import links the IBAN in its file to the chosen account. Later files
with this IBAN find the account by themselves. The link exists as long as an
import with that IBAN does, so undoing a wrong assignment removes it. A file is
refused if its IBAN belongs to another account, if the chosen account already has
another IBAN, or if its reports do not all name the same IBAN (or all none).

### Duplicate detection

Booked entries are compared with the booked transactions of the account. Each
transaction can be matched by one entry only. In this order:

1. **Bank reference:** same reference, amount, currency, and booking date, and no
   differing counterparty IBAN: present. A reference is ignored if it is a
   placeholder (`NONREF`, `NOTPROVIDED`, nothing but zeros and punctuation) or if
   several entries of the file or several transactions share it.
2. **Fingerprint:** booking date, amount, currency, counterparty name, purpose,
   and end-to-end reference, ignoring case, white space, and Unicode forms:
   present, once per occurrence. This does not apply if both sides have bank
   references or counterparty IBANs that differ.
3. **Uncertain:** the entry is left over and an unmatched transaction has its
   reference, its fingerprint, or its amount and currency together with its
   booking date and no differing counterparty IBAN. Up to 3 days apart also
   counts if no file of this format has stated that transaction, because formats
   may date differently.
4. Otherwise the entry is new.

camt.052 and CSV exports of one account word transactions differently and often
have no common reference, so switching between them leads to uncertain entries.
An entry still counts as new if the two formats state different amounts (for
example a batch that only one of them splits), different counterparty IBANs, or
booking days more than 3 days apart.

The user decides for each uncertain entry whether it is one of the candidates or
new. Every present entry, including those decisions, is stored as a sighting, so
the same wording is recognized the next time.

An upload that holds the same transaction in two reports counts it twice.

### Pending transactions

Pending entries are not matched. They last until the next confirmed import of the
account, even if that file holds only older or no pending entries. Because they
are only hidden, undoing that import brings them back.

### Balances

For each report with an opening and a closing balance, opening plus booked
entries must equal closing. A mismatch is shown with its difference and blocks
the confirmation. A missing balance or several currencies make the report
`not_verifiable`, which does not block.

After the check, a confirmed import stores the closing balance with the latest
date of its reports. If several currencies end on that day, none is stored. Undoing
the import removes it with the batch.

### Confirmation

The confirmation takes the database's write lock, compares the file again, and
stores everything in one transaction. It is refused if the result differs from
the preview. If nothing would change (no new or uncertain entry, the same pending
entries, and the IBAN already linked), it is refused and no import is recorded.

### Coverage

Confirming stores the days that the upload covers: for each report its stated
period, else the booking dates of its booked entries; one upload counts as one
period from the earliest to the latest of these days. An upload with neither
covers nothing. For imports without a stored period (demo data, and imports from
before migration `0003`) the booking dates of the booked transactions that they
hold stand in.

The periods of an account are merged when they overlap or touch. The days between
the merged periods are gaps. Without a stated period, days without bookings at
the edge of an export look uncovered, so overlapping exports avoid false
warnings. A file that is refused with `nothing_to_import` extends no period.

A file read with a profile never states its period. For one that holds a whole
calendar month, as some card issuers export them, the user can name the month
when confirming. The import then covers exactly that month, whatever the booking
dates are, but never the current day or later: a month that is still running is
covered up to the day before the import. The preview offers the months in which
something was bought or booked, because a purchase can be booked in the month
after the one that the export is about. Nothing is preselected, since a wrong
month would hide missing data.

Days inside a gap that nothing was booked on, such as a holiday between two
exports, can be confirmed as empty (`empty_periods`). A confirmed period counts
as covered and merges with its neighbours. Only days that all lie in one current
gap can be confirmed, so no imported or already confirmed day is declared
empty. The confirmation is a manual decision: later imports and undoing them
leave it alone, and withdrawing it brings the gap back if nothing else covers it.

An import without a stated period ends at its last booking, although the export
may have been about more days. The user can therefore state until when an account
is current. This confirms the days after the last covered one until that day as
empty, in the same table, so it can be withdrawn in the same way. The day must be
over and not covered yet, and the account needs a covered day to continue from.
No day is preselected, since a wrong one would hide missing data.

### Editing and deleting accounts

An account may change its type freely between `checking`, `savings`,
`settlement`, and `building_savings`, whose transactions mean the same. To or from `credit_card`
and `securities`, which store fields of their own, it may change only while it
has no transactions; otherwise the change is refused with
`account_type_locked`. Leaving `building_savings` removes the terms of the
contract. The type is read wherever it matters, so a change takes effect at once;
manual decisions stay as they are.

Deleting first shows what goes with the account, with a token over that state
and the account's name, type, transactions, and latest manual change. The
deletion is refused with `account_changed` if the token no longer fits. In one
database transaction it removes the account's imports with their sightings and
IBAN, its transactions with their categories, transfer sides, series members,
document links, and proof exemptions, and its terms and empty periods. Transfers
that lost a side and series without payments go away, as after an undo, and the
automatic categories are brought up to date. Other accounts stay unchanged, and
the files can be imported again into a new account.

### Undo

Any import can be undone, not only the latest one. It removes the transactions
that only this import holds, including its pending ones. A transaction that a
later import holds too passes on to that import and keeps its details and manual
changes. If a transaction that would be removed was changed by hand, the undo is
refused unless the request says to discard manual changes. Whatever changes a
transaction by hand sets `changed_manually_at`: categories, transfers, series
decisions, notes, and linking or unlinking a document. A removed transaction
takes its document links along; a series that has no payments left goes away
with its links, and the undo preview lists those series
(`series_losing_documents`).

## API

| Request | Result |
| --- | --- |
| `GET /api/health` | `{"status": "ok"}` |
| `GET /api/accounts` | Accounts in the order of their creation: `id`, `name`, `type` |
| `GET /api/accounts/coverage` | For every account: `account_id`, `last_imported_at`, `periods` (including the periods confirmed as empty), `gaps`, and `confirmed_empty` (with `id`), each with `start` and `end` (both included) |
| `POST /api/accounts/{id}/empty-periods` with `start` and `end` | `201` and the confirmed period with `id`; `404` `account_not_found`, `409` `not_a_gap` if the days are not all in one gap, `422` if it ends before it starts |
| `POST /api/accounts/{id}/current-until` with `until` | `201` and the period confirmed as empty, with `id`; `404` `account_not_found`, `409` `nothing_covered`, `already_covered`, or `day_not_over` |
| `DELETE /api/accounts/empty-periods/{id}` | `204`; `404` `empty_period_not_found` |
| `POST /api/accounts` with `name` and `type` | `201` and the new account |
| `GET /api/accounts/summary` | Accounts in the order of their creation with `import_count` and `transaction_count` |
| `PATCH /api/accounts/{id}` with `name`, `type`, or both | The changed account; `404` `account_not_found`, `409` `account_type_locked` if the type does not fit its transactions, `422` if nothing is to change |
| `GET /api/accounts/{id}/deletion` | What deleting would remove: `imports`, `transactions`, `manual_changes`, `transfers`, `series`, `unlinked_contracts`, `document_links`, `series_losing_documents`, `has_terms`, and a `token`; `404` `account_not_found` |
| `DELETE /api/accounts/{id}?token=` | `204`; `404` `account_not_found`, `409` `account_changed` if anything changed since the token was given |
| `GET /api/building-savings` | Building savings accounts in the order of their creation: `account_id`, `name`, `contract_sum_minor`, `contract_sum_currency`, `contract_sum_exponent`, `tariff`, `contract_start`, `interest_rate` and `rating_figure` (exact decimal text), `rating_date`, `balances` (per currency `currency`, `currency_exponent`, `balance_minor`), and `last_booking_date` |
| `PUT /api/building-savings/{id}` with `contract_sum` (`amount` and `currency`), `tariff`, `contract_start`, `interest_rate`, `rating_figure`, `rating_date`, each optional | The account as listed; `404` `account_not_found`, `409` `account_type_mismatch`, `422` `invalid_contract_sum` |
| `POST /api/imports/preview` with `file_name`, `content`, optional `account_id` and `profile_id` | The preview: account, `profile_id` of a CSV file, `token`, `has_changes`, `months` that a file read with a profile can be about, counts, replaced pending entries, balance checks, notices, and entries with their matches and candidates |
| `POST /api/imports` with `file_name`, `content`, `account_id`, `token`, `decisions`, optional `profile_id` and `month` (`2026-03`, one of the `months` in the preview) | `201` and the new import |
| `GET /api/imports` | Imports, newest first: `id`, `account_id`, `source_name`, `source_format`, `imported_at`, `transaction_count` |
| `GET /api/imports/{id}/undo` | What an undo would do: `removed`, `kept`, `manual_changes`, `unlinked_contracts` (`id` and `name` of the contracts whose series would have no payments left), and `series_losing_documents` (`id`, `name`, and `document_count` of the series with linked documents that would have no payments left) |
| `DELETE /api/imports/{id}`, optionally `?discard_manual_changes=true` | `204` |
| `POST /api/transactions/search` with optional filters, `sort`, `order`, `page`, `page_size` | `items` of the page, `matching_count`, `totals` per currency, and `pending_count` |
| `GET /api/transactions/{id}` | All details, `purpose_lines`, `import_origin`, `contract` (`id` and `name` of the contract its series pays for, or null), and `proof_exemption` (`reason` and `exempted_at`, or null); `404` `transaction_not_found` |
| `PUT /api/transactions/{id}/cost` with `cost` (decimal text or `null`) | The transaction with its `cost_minor`; only for `transfer_in` (`409 cost_not_allowed`), not negative and exact (`422 invalid_cost`) |
| `PUT /api/transactions/{id}/note` with `note` | The transaction with its note; empty or `null` removes it |
| `GET /api/transfers` with optional `page`, `page_size` | Linked transfers, newest first: `items` (`id`, `source`, `transactions`, outgoing first) and `total` |
| `POST /api/transfers/detect` | Links the certain pairs: `linked`, and `suggestions` with `outgoing`, `incoming`, and `certainty` |
| `POST /api/transfers` with `transaction_ids` (one or two) | `201` and the transfer |
| `DELETE /api/transfers/{id}` | `204`; a pair is remembered as rejected |
| `POST /api/transfers/rejections` with two `transaction_ids` | `204` |
| `GET /api/contracts` | `items` (contracts by name, each with its terms, `schedule` with `missing`, `end`, `deadline`, `missed`, `term_over`, and the derivation `steps`, `due_soon`, linked `series`, and the `comparison`) and `lead_days` |
| `POST /api/contracts` with `name` and optional terms, `price` (`amount` as a decimal string and `currency`), and `series_ids` | `201` and the contract |
| `PUT /api/contracts/{id}` with the same fields | The contract; absent fields are cleared |
| `DELETE /api/contracts/{id}` | `204`; its series stay, its document links go |
| `PUT /api/contracts/settings` with `lead_days` | The lead time |
| `GET /api/securities/holdings` | `holdings`: per account, symbol, and currency the `quantity` (exact decimal text), `invested_minor`, `bought_minor`, `sold_minor`, `realized_minor`, `incomplete`, `cost_missing`, `takes_isin` (the symbol is a WKN), `isin` (as entered, or null), `name`, `last_booking_date`, `currency_exponent`, and, null without a price, `price` (exact decimal text), `price_date`, `price_exchange`, `price_converted_from`, `market_value_minor`, and `gain_minor` |
| `PUT /api/securities/isin` with `symbol` (a WKN) and `isin` (or `null`, which removes it) | `symbol` and `isin` without spaces and in capitals; `422 invalid_isin`, `409 isin_not_allowed` if the symbol is no WKN, `404 security_not_found` |
| `GET /api/securities/prices` | `enabled`, `daily`, `key_stored`, `last_success_at`, `last_attempt_at`, and `last_problem` (a code); never the key |
| `GET /api/local-model`, `PUT /api/local-model` with `enabled`, `model` | The settings of the local model; switching it off cancels a run |
| `GET /api/category-suggestions` | `enabled`, `state` (`idle`, `running`, `cancelling`), `done` and `total` payees of the run, `problem`, `open_count`, `unknown_count`, and `items` (`id`, `category_id`, `transaction_ids`, up to three `examples`) |
| `POST /api/category-suggestions/run`, `DELETE /api/category-suggestions/run` | Starts or cancels a run; the same answer |
| `POST /api/category-suggestions/{id}/reject` | Hides a suggestion; the same answer |
| `PUT /api/securities/prices` with `enabled`, `daily`, optional `key` | The settings; an absent key keeps the stored one |
| `DELETE /api/securities/prices/key` | The settings; the connection is off afterwards |
| `POST /api/securities/prices/refresh` | The settings after fetching the prices; after a problem, prices that arrived before it are kept |
| `GET /api/paperless` | `enabled`, `base_url`, `remote` (the address is another computer), and `token_stored`; never the token |
| `PUT /api/paperless` with `enabled`, `base_url`, optional `confirm_remote` and `token` | The settings; an absent token keeps the stored one, a changed address without a token removes it |
| `DELETE /api/paperless/token` | `204`; also if none is stored |
| `POST /api/paperless/test` | `version` (from `X-Version`, or null) and `document_count` of the instance |
| `GET /api/document-links` with exactly one of `transaction_id`, `series_id`, `contract_id` | `links` (`id`, `document_id`, `kind`, `confirmed_at`, `title`, `document_date`, `missing`, `url`) by document ID, and `paperless`: `connected`, or the code that kept Paperless from being asked |
| `POST /api/document-links` with exactly one target, `document_id`, and `kind` | `201` and the link with its snapshot |
| `DELETE /api/document-links/{id}` | `204`; needs no connection |
| `POST /api/missing-proof/search` with optional `account_ids`, `booked_from`, `booked_to`, `category_id`, `min_amount`, `include_income`, `sort` (`amount`, `booking_date`), `order`, `page`, `page_size` | `items` without proof, `matching_count`, and the `min_amount` applied; needs no connection |
| `GET /api/missing-proof/obligations` | `contracts` (`id`, `name`, `provider`, `series_ids`) and `series` (`id`, `name`, `interval`, `currency`, `currency_exponent`, `latest_amount_minor`) without a contract document |
| `PUT /api/missing-proof/exemptions/{transaction_id}` with `reason` | The exemption (`reason`, `exempted_at`); a new reason replaces the old one |
| `DELETE /api/missing-proof/exemptions/{transaction_id}` | `204`; `404` `proof_exemption_not_found` |
| `GET /api/missing-proof/settings`, `PUT` with `min_amount` | The default minimum as a decimal string with two places, `50.00` unless changed |
| `GET /api/transactions/{id}/document-suggestions` | `suggestions` (`document_id`, `title`, `document_date`, `correspondent`, `level`, `criteria`, `passage`, `linked_elsewhere`, `url`), best first, at most 10; `window_days` searched, or null if nothing was searched; and `paperless`: `connected`, or the code that kept Paperless from being asked (then no suggestions) |
| `POST /api/transactions/{id}/document-suggestions/{document_id}/rejection` | `204`; also if already rejected |
| `GET /api/paperless/suggestion-settings` | `excluded_tags`, `excluded_document_types` (Paperless IDs), `window_days` (default 14), `yearly_window_days` (default 45) |
| `PUT /api/paperless/suggestion-settings` with the same fields | The stored settings; IDs sorted and once each, at most 200 per list, windows 1 to 366 days |
| `GET /api/paperless/choices` | `tags` and `document_types` of Paperless (`id`, `name`), by name; read on request and never stored |
| `GET /api/backup/automatic` | Automatic backups: `enabled`, `folder`, `interval` (`daily`, `weekly`), `keep`, `passphrase_stored`, `last_backup_at`, `last_backup_file`, `current_at`, `last_attempt_at`, `last_problem`, `stale`, and `same_filesystem`; never the passphrase. `503` `keyring_unavailable` |
| `PUT /api/backup/automatic` with `enabled`, `folder`, `interval`, `keep`, and an optional `passphrase` | The same as `GET`; `409` `backup_folder_required`, `backup_folder_not_absolute`, `backup_folder_missing`, `backup_folder_not_writable`, `backup_folder_in_repository`, or `backup_passphrase_required`; `503` `keyring_unavailable` |
| `POST /api/backup/automatic/run` | Writes a backup now, even without changes, and answers as `GET`; a failure is reported in `last_problem` |
| `POST /api/backup` with `passphrase` | The encrypted backup as `application/octet-stream`, an attachment named `finanzuebersicht-<date>.backup`, with `Cache-Control: no-store` |
| `GET /api/csv/profiles` | Profiles in the order of their creation: `id`, `name`, `profile` |
| `POST /api/csv/profiles` with `name`, `profile`, `content` | `201` and the new profile, only if it reads the whole file |
| `DELETE /api/csv/profiles/{id}` | `204`; imports stay as they are |
| `POST /api/csv/inspect` with `content`, optional `encoding`, `delimiter`, and `sheet` | For CSV the `encoding` and `delimiter` used (suggested if not given); for an `.xlsx` file (recognized by its signature) `sheets` and the `sheet` shown (the first if not given), with `encoding` and `delimiter` null. Always the first 30 `rows`, each with `line` and `fields` |

Amounts in a preview, including balance differences, come with
`currency_exponent`, the number of decimal places of the currency.

`content` is the file as base64. A multipart upload is not used because it would
write larger files unencrypted to a temporary directory. A request body may be as
large as the largest file as base64 plus 1 MiB; larger ones get `413`
`request_too_large`. A decision is `{"position": …, "same_as": …}` with the ID of
a candidate, or `null` for a new transaction.

Refusals have a code as `detail`:

| Status | Codes |
| --- | --- |
| `404` | `account_not_found`, `import_not_found`, `profile_not_found`, `transaction_not_found`, `transfer_not_found`, `contract_not_found`, `category_not_found`, `series_not_found`, `document_not_found` (Paperless does not show the document to the token), `document_link_not_found`, `suggestion_not_found` |
| `409` | `account_required`, `account_mismatch`, `account_type_mismatch`, `preview_outdated`, `balance_mismatch`, `nothing_to_import`, `manual_changes`, `profile_required`, `several_profiles`, `already_linked`, `series_not_confirmed`, `series_linked`, `remote_not_confirmed`, `paperless_disabled`, `paperless_url_required` (test or link without an address), `paperless_token_missing`, `document_already_linked`, `prices_disabled`, `prices_key_missing`, `local_model_disabled`, `local_model_too_many_categories`, `local_model_not_local` (saving a cloud model) |
| `422` | `several_accounts`, `invalid_decisions`, `invalid_month`, `invalid_transfer`, `invalid_price`, `invalid_paperless_url`, `insecure_paperless_url`, `paperless_url_required` (enabling without an address), `invalid_document_target` |
| `502` | `paperless_unreachable`, `paperless_timeout`, `paperless_certificate`, `paperless_redirect`, `paperless_token_rejected`, `paperless_forbidden`, `paperless_not_found`, `paperless_unsupported_version`, `paperless_unexpected_status`, `paperless_response_too_large`, `paperless_invalid_response`, `prices_unreachable`, `prices_timeout`, `prices_certificate`, `prices_redirect`, `prices_key_rejected`, `prices_limit_reached`, `prices_unexpected_status`, `prices_response_too_large`, `prices_invalid_response`, `local_model_unreachable`, `local_model_timeout`, `local_model_not_installed`, `local_model_not_local`, `local_model_unexpected_status`, `local_model_invalid_response` |
| `503` | `keyring_unavailable` |

An unreadable file gets `422` with `code` `invalid_file`, the parser's `problem`,
and its `location`.

Names are trimmed, have 1 to 100 printable characters, and need not be unique.
The type cannot be changed. Unknown fields and other invalid input get `422`.

### Transaction list

The search is a `POST`, so that search terms are neither in a URL nor in a log
(there is no access log, and errors name fields, never values). Filters combine
with AND: `account_ids`, `booked_from` and `booked_to` (both days included; a
pending entry without a booking date never matches a period), `status`,
`direction` (`income` or `expense`), `transfer` (`true`: only transfers, `false`: none), `currency`, and `min_amount` and
`max_amount`, which bound the size of an amount whatever its sign and need a
`currency` (decimal strings such as `"12.50"`, read exactly). `text` is split
into words; every word has to occur in the counterparty, IBAN, purpose, note, or
one of the references. The comparison ignores case and Unicode normalization,
through the SQL function `fold` that every connection registers; a word is never
part of an SQL pattern, so `%` and `_` are ordinary characters. Sorting is by
`booking_date` (entries without one last), `amount` (signed), or `counterparty`
(by code point, not by German collation), with the ID as tie-breaker, so pages
are stable. A page has at most 100 entries; a page beyond the end is empty.
The transactions, transfers, and missing proof lists each remember the chosen
page size (5, 10, 25, 50, or 100) in the browser storage of this browser
(`paging/pageSize.ts`); it holds only the number, never transaction data. A
stored value that is not one of these sizes, or storage that is unavailable,
gives the default of 50.

`totals` are computed in the database over everything that matches the filters,
not only the page: per currency the sum of incoming and of outgoing booked
amounts and the number of booked entries. Currencies are never added up and
pending entries are left out; `pending_count` says how many matched, `transfer_count` how many booked transfers, and `asset_movement_count` how many booked trades, deposits, and withdrawals were left out. The list
shows only `current_transactions()`.

A note belongs to the transaction row (migration 0005), not to an import, so a
later import that finds the transaction again leaves it alone, and it passes on
with the transaction when the first import is undone while a later one holds
it. Saving a note marks the transaction as changed manually, so undoing an import
that would remove it asks first. A pending entry that a later import replaces
loses its note together with the entry.

### Market prices

Optional and off by default: closing prices from EODHD (`eodhd.com`), so that
holdings show a value. Only the backend connects.

- **What is sent**: the ISIN of each security that is held now (quantity above
  zero) and the key; nothing else about the holding. Of symbols that are no
  ISIN, only the cryptocurrencies in `config.PRICES_CRYPTO_SYMBOLS` (`BTC`, `ETH`)
  are asked for, because a ticker may mean something else at the service.
- **WKN**: a symbol of six capitals or digits, as comdirect exports it, is never
  sent. The user enters the ISIN once per security
  (`PUT /api/securities/isin`); it is not derived, because WKN and ISIN are
  related for German securities only. The check digit catches most typing errors,
  but not a valid ISIN of another security. Prices are stored under the ISIN, so
  another ISIN never shows the price of the earlier one, and a security held at
  two banks is asked for once.
- **Key**: the keyring entry `market-price-key`, never stored elsewhere, logged,
  or returned. EODHD takes it as a query parameter, so request addresses are
  never logged and errors carry a code only. Deleting it switches the connection
  off.
- **Requests**: `GET https://eodhd.com/api/search/<ISIN>`, one per security, with
  verified certificates, 10 seconds timeout, no retry, no redirect, no proxy, and
  at most 256 KiB (`config.PRICES_*`). Prices are parsed as exact decimals.
- **Listing**: only results with exactly this ISIN, a positive price, a day, and
  the currency of the position count; these prices are never converted. Xetra comes first,
  then Frankfurt, then the primary listing, then the exchange code in
  alphabetical order. A listing whose price is over 7 days older than the newest
  one is left out. Bonds are left out, because they are quoted in percent.
- **Cryptocurrencies**: `GET https://eodhd.com/api/eod/<ticker>-USD.CC`, one per
  coin, and once per fetch `EURUSD.FOREX`, for the last 14 days before today in
  UTC: today has no close yet. Days with one repeated value fill a gap at the
  service and are left out. Ether has no price in euros there, so every coin is
  read in US dollars and divided by the rate of the same day, or the last one up
  to 7 days before it; the price is rounded to 6 places and `converted_from` names
  the currency of the quote. A position in another currency than EUR or USD stays
  without a price.
- **Fetch**: on request, or once per UTC day (the day EODHD counts) while the app
  runs, at the start if it is due. After a failure the daily fetch is tried again
  an hour later at the earliest; after a used-up limit, the next day. The first
  problem ends a fetch, prices that arrived before it are kept, and securities
  with the oldest price go first next time.
- **Value**: quantity times the newest stored price, exact and rounded once, half
  away from zero; `gain_minor` is the value minus `invested_minor`. Both are null
  without a price and for a quantity of zero or below. After a stock split the
  value is wrong until the new quantity is imported.
- The [net worth](#net-worth) counts a holding with its value once it has a price,
  and at cost until then.

### Paperless-ngx

One of the outgoing connections of the app, optional and off by default. Only the
backend talks to Paperless; the browser asks the app's own API, so the
Content-Security-Policy stays as it is. Setup: [Paperless-ngx](paperless.md).

- **Settings**: `paperless_enabled` and `paperless_base_url` in the `settings`
  table (no migration needed). The token is the keyring entry
  `paperless-token` of the data set's service, next to `database-key`; it is
  never stored in the database or configuration, logged, or returned.
- **Addresses** (`paperless_client.parse_address`): `http` or `https`, a host
  (a DNS name of letters, digits, dots, and hyphens, or an IP address without
  an IPv6 zone), an optional port and path, no user name, query, or fragment, at most 500
  ASCII characters; stored without a trailing slash. `localhost` and loopback
  IP addresses count as this computer; names are not resolved. Any other
  address needs `https` and `confirm_remote`; plain `http` to it is refused even
  confirmed, and also while the connection is off.
- **Requests**: `http.client` from the standard library, which follows no
  redirects and uses no proxy from the environment. HTTPS uses
  `ssl.create_default_context()`, so certificates and host names are always
  verified. Every request sends `Accept: application/json; version=10` and
  `Authorization: Token …`, has a timeout of 5 seconds, is tried once, and
  reads at most 1 MiB (`config.PAPERLESS_*`). A `406` or an `X-Api-Version`
  below 10 means an unsupported version; 3xx is reported, never followed.
  The body must be JSON (`application/json`), parse without exhausting the
  recursion limit, and pass a strict Pydantic model.
- **Connection test**: `GET <base>/api/documents/?page_size=1` returns the
  number of documents the token may see in `count`; the version comes from the
  `X-Version` header and is shown as given if it matches a short version
  pattern.
- **Off**: no request at all while disabled, without an address, or without a
  token; the test answers with a refusal instead.
- A changed address removes the stored token unless the same request brings a
  new one, so a token never reaches an instance it was not entered for.

#### Document links

- **Linking** by document number needs the connection. The backend asks
  `GET <base>/api/documents/{id}/?fields=id,title,created` and
  `GET <base>/api/documents/{id}/metadata/` and keeps only the title (at most
  200 characters), the date (`YYYY-MM-DD`, since API version 9 a plain date),
  and the original checksum (hex). The content is never asked for or stored. A
  `404` means the token cannot see that document (`document_not_found`).
- **Listing** shows the snapshots from the database. If links exist and the
  connection is set up, one request per 100 documents
  (`GET <base>/api/documents/?id__in=…&fields=id&page_size=…`) finds the ones
  Paperless no longer shows; they are marked `missing`, never removed. Without
  the connection, or if Paperless fails, `missing` is null and `paperless`
  names the reason; the page shows it as a neutral notice. No links, no request.
- **Opening** a document is a link to `<base>/documents/{id}/details` in a new
  tab (`rel="noopener noreferrer"`), built from the stored address on every
  request, so moving Paperless only changes the setting. The browser opens it
  on its own; the app sends nothing.
- **Changes by hand**: linking or unlinking a document of a transaction sets
  its `changed_manually_at`, so undoing its import asks first. Taking back a
  series with links, or deleting a contract with links, asks first and names
  their number; series and contracts carry `document_count` for that. Links
  survive new imports and re-running rules and series detection, because
  they point at stored rows that these never replace.
- **Backups** contain the table like every other.

#### Receipt suggestions

Transparent rules only, in `receipt_matching` (pure) and
`receipt_suggestions` (database and requests). Nothing is linked
automatically.

- **Reference date**: the purchase date, otherwise the booking date; without
  either nothing is searched. The window around it is `window_days` (14), or
  `yearly_window_days` (45) for a transaction of a confirmed yearly series,
  both inclusive and stored in `paperless_suggestions` in the `settings` table.
- **Requests**: per amount, the booked one and, for a card payment in another
  currency, the original one, two searches with
  `created__gte`/`created__lte` for the window, `tags__id__none` and
  `document_type__id__none` for the exclusions, `fields` limited to id, title,
  created, correspondent, document type, tags, and content, and at most 25
  results: `content__icontains` with the amount without its thousands (for
  1.234,56: `234,56`, which matches both German forms), and the full-text
  `query` with the amount as a quoted phrase (`"1234,56"`). For remembered
  correspondents a third search asks `correspondent__id__in`. Such an answer
  may be up to 8 MiB, because it holds the content. The names of the
  correspondents come from `GET <base>/api/correspondents/?id__in=…`. A zero
  amount is not searched for.
- **Local checks**: every result is checked again. Excluded tags and document
  types never become suggestions. The absolute amount must appear on its own,
  not inside a larger number (`49,99` is not found in `149,99`, `1.049,99`, or
  `49,995`); German notation with or without thousands separators is a strong
  match, English notation a weak one (`amount_english`), and the foreign amount
  is `original_amount`. Names are compared after removing case, accents,
  punctuation, and the legal forms GmbH, AG, SE, KG, e. V., Ltd, Inc (also
  GmbH & Co. KG): they match if the words of one appear in the other
  (`correspondent`). A remembered correspondent counts despite another name
  (`remembered`). Without a correspondent, all words of the counterparty in the
  title and content are a weak match (`name_in_text`).
- **Ranking** (`level`): amount, counterparty, and date
  (`amount_counterparty_date`) before amount and date (`amount_date`) before
  counterparty and date without amount (`possible`). A date alone, and a date
  outside the window, are never a suggestion. Within a level: remembered
  correspondents first, then strong before weak matches, then the closer date,
  then the lower document ID.
- **Explanation**: `criteria` lists what matched besides the date, and
  `passage` the text 60 characters around the amount on one line. The page
  renders it as plain text. Documents linked elsewhere are shown with
  `linked_elsewhere` instead of being hidden; documents already linked to the
  transaction, or rejected for it, are left out.
- **Decisions**: confirming is `POST /api/document-links` with kind
  `receipt`; it also remembers the document's correspondent for the
  normalized counterparty. Rejecting stores a `document_rejections` row. Both
  set `changed_manually_at`, so undoing the import asks first.
- **Privacy**: the content is checked in memory and never stored, logged, or
  returned beyond the passage. Without the connection, or if Paperless fails,
  the list is empty and `paperless` names the reason; the page explains it.
- **Excluding**: the settings page reads the tags and document types from
  `GET <base>/api/tags/` and `/api/document_types/` page by page (250 each, at
  most 2000 in total). Stored IDs that Paperless does not list stay shown by
  number.

#### Missing proof

The list in `proof_search` uses the stored links only, so it works while
Paperless is off; it sends no request to Paperless.

- **Transactions**: booked expenses (with `include_income` also income) that
  are neither transfers nor trades, deposits, or withdrawals, whose category
  needs proof, and whose size reaches the minimum. A subcategory needs proof
  when it or its parent is marked; a `category_id` filter takes any category
  with its subcategories instead. Uncategorized transactions never appear by
  default. Pending entries never appear.
- **Covered**: a document linked to the transaction, to the confirmed series
  it belongs to, or to the contract that series pays for, of any kind, and an
  exemption with a reason. Marking and unmarking set `changed_manually_at`, so
  undoing the import asks first.
- **Minimum**: one decimal value (default `50.00`, stored as
  `proof_min_amount` in `settings`) applied in the currency of each
  transaction, inclusive and in minor units; a fraction that a currency cannot
  pay rounds up (49.50 is 50 yen). Sizes are sorted within a currency, largest
  first by default.
- **Contracts and series**: contracts that have not ended, and confirmed
  series that are not ended and pay for no contract, without a document of
  kind `contract`. A contract and the series that pay for it are one
  obligation: a contract document linked to any of them covers all, and such
  a series is listed with its contract only.

### Dashboard

`POST /api/dashboard` with `account_ids` (empty: all) and `months` (1 to 36,
default 12) returns, with every sum computed in the database:

- `months`: the window of calendar months, ending at the month of the newest
  counted transaction (not at today's date, so old data still shows). Each has
  `first_day`, `last_day`, and `complete`. A month is complete only if every
  selected account that has any import covers all its days (see
  [coverage](#coverage)); the current month, a gap, and an account that starts
  later therefore mark it incomplete. For the running month, `current_until` is
  the last day until which all of these accounts are covered from its start; it
  is null if one is not, and for every other month. Building savings accounts are booked about
  once a year, so they are left out of this check and of `gaps`, unless no other
  selected account has an import. The sums include them either way.
- `currencies`: one block per currency, never added up. It has per month
  `income_minor`, `expense_minor` (negative), `net_minor`, and `booked_count`,
  and a category matrix. A category row sums the booked amounts of a top-level
  category with its subcategories per month, expenses negative, so a refund
  reduces it. A row with `category_id` null holds the uncategorized, so that no
  amount drops out. The `change_minor` is the newest month minus the one before.
- `gaps`: days between imports of an account that fall into the window.
Pending entries, transfers, and asset movements of securities accounts (trades, deposits, withdrawals) never count. Monthly income and expense add up
positive and negative amounts, as the transaction list does, so a refund in a
category counts as income there and reduces the category in the matrix; with
the filters of a figure (booked, no transfers, one currency, the month, and the
direction or category) the list shows exactly the transactions behind it and its
totals equal the figure.

### Net worth

`GET /api/net-worth` returns the latest known value of every account and the
history of their total, per currency and never added up across currencies. It
ignores the dashboard's account choice: it is always the total of all accounts.
Each value has a `basis`:

- `stated`: the newest closing balance that an imported file stated (for every
  type but building savings; the newest import wins for a day). Imports from
  before migration 0008 have none.
- `computed`: building savings accounts, the running sum of their booked
  transactions, as on their own page. Their stated balances are left out, so
  that the same money does not count twice. The cash of securities accounts is
  computed in the same way, since broker exports state no balance; if a file did
  state one in that currency, it is used instead. The cash is right only if the
  imports reach back to the opening of the account, which the page says;
  `incomplete` is true if it is below zero. An order and its execution that both
  appear as withdrawals are both deducted. Trades from an export whose cash moves
  on another account (`cash_elsewhere` of the [broker profile](#broker-csv)) are left out.
- `market`: securities accounts, the holdings with a
  [closing price](#market-prices) in their currency: quantity times the latest one.
- `cost`: securities accounts, all other holdings: the invested money by average
  cost (see [securities accounts](#securities-accounts)). This is not a market value; `incomplete`
  is true if more was sold than the imports show or the cost of a transfer is missing.

So a securities account has a row for its cash and up to two for its holdings
("… – Guthaben" and "… – Depot"). A holding that
was sold completely adds no value of its own.

`as_of` is the day the value comes from; for a market value it is the day of the
oldest price in it. Accounts without any value are listed
in `missing_account_ids` and do not count. A total's `points` hold its sum on
every day on which a value changed: each account counts from its first value
on and keeps its latest value until the next one; nothing is estimated in
between. A holding counts with its cost until the day of its first price and with
the latest price from then on; earlier prices are not loaded, so the total can
jump on that day. Pending entries never count.

## User interface

Areas, chosen in a grouped navigation and without a router: the dashboard (the
start); money movements (the transaction list, the figures by category, the inbox, transfers);
commitments (recurring payments, contracts, missing proof); assets (securities, building savings); and
administration (categories, the import, the backup, the settings). `navigation/areas.ts`
defines the areas and groups once. On wide screens the navigation stands beside
the page; on narrow ones it opens as a drawer from a menu button and closes
after a choice, so no area is ever cut off. The active entry carries
`aria-current="page"`.

Each area's code is loaded on first use (`React.lazy` in `App.tsx`), so the
start loads less code; `AreaFrame.tsx` says that the area is loading and, if its
code cannot be loaded (for example after a rebuild while the page stayed open),
asks to reload the page. `vite.config.ts` puts React and the other libraries in
chunks of their own, so no chunk exceeds Vite's warning limit of 500 kB. Every
chunk lies in `frontend/dist/assets` and is served by the app itself, so the
Content-Security-Policy stays as it is.

The dashboard starts with the net worth: the total per currency and a table of
every account's value with its basis ("Saldo laut Auszug", "aus den Buchungen
berechnet", "Kurswert", or "Einstandswert, kein Kurswert") and its day; accounts without a
value are named below it. Their history ("Verlauf", a line chart with its table)
opens on request. Below follow the income and expense per month: a bar chart
whose figures of a month show while the pointer rests on it, and their table,
which opens on request as well. Both remember in the browser only whether they
are open. The figures by category have an area of their own ("Nach Kategorie")
with the same account and period choice and the note on uncategorized amounts.

The monthly figures load when the page opens and when the account or period
changes. Every amount in their tables is a button that opens the transaction
list with the filters of that figure (a remount with start filters; nothing
goes into the address or storage). The charts are inline SVG from bundled code
(no library, so the Content-Security-Policy stays as it is). Positions are
computed for drawing only. Each chart has a name and a table with every figure
next to it; expenses are hatched and carry a minus sign, so color is never the
only cue. Incomplete months carry a warning sign and the word "unvollständig";
a running month with `current_until` shows that day instead.

Below the monthly figures, the dashboard lists the deadlines of active contracts within the lead
time; without any, the section is left out. A passed deadline is not listed
there: the contract simply renewed, which is no task for the user.

The contracts area lists every contract with its next end, deadline, a neutral
note on a passed deadline, what is missing, and the derivation as a list of steps. A dialog
creates and edits a contract; it offers the confirmed series that pay for no
other contract. Deleting asks first. The calendar export is built in the
browser (`contracts/calendar.ts`, RFC 5545): one all-day event per active
contract with a deadline, on that day, with a reminder as many days ahead as
the lead time. By default the title is only "Kündigungsfrist"; the name goes in
only if the user ticks the box, and amounts and contract numbers never do. The
file is saved through a temporary object URL. The texts come from the
translation layer.

The transaction list loads again after a filter, sort, page, or note
changes; the filters apply on submit and are not stored anywhere. Amounts are
typed in German notation and sent as decimal strings; the frontend adds nothing
up. The detail dialog shows every purpose line and the import origin and edits
the note.

The securities area loads the holdings when it opens and shows, per securities account, a table of quantity, invested money, bought and sold cash, the realized result (with its sign), and the last booking; a negative quantity carries a warning. It shows no prices. The transaction list names a trade by kind and quantity, and its details show the security, symbol, quantity, and price.

The transfers area searches when it opens, lists the suggestions with a link and
a reject button each, and lists the linked transfers with a button to unlink
them. In the transaction list, two selected transactions can be linked, and the
details can mark one transaction as a transfer whose other account is not
imported or unlink it.

The import area is one page. Chosen files are read into memory and previewed one
by one; each keeps its own account choice, decisions, and errors. A counter marks
changes of the stored data: after a confirmation or an undo, all open previews
and the lists are loaded again, so that overlapping files are compared with what
is stored now. Accounts are created on the accounts page only. A decision is dropped if the candidates of its
entry change, and all of them if another CSV profile is chosen.

A CSV file additionally offers the choice of a profile and the dialog that maps
its columns: encoding, delimiter, header row, and columns. Only encoding and
delimiter are suggested, and German date and number formats are preselected; no
column is guessed. Saved profiles are listed below the imports and can be
deleted. Nothing about files or transactions goes into the address or the
browser storage, so reloading the page forgets the chosen files.

The securities page shows price, day, exchange, value, and gain per holding, says
"kein Kurs" where there is none, and has a button that fetches prices now. The
settings area holds the switches for it and the key, and says what is sent.

The settings area also holds the Paperless connection: a switch, the address, the
token (a password field that stays empty; a note says whether one is stored),
saving, removing the token, and the test, which only runs on saved settings.
While the connection is off, a neutral notice says that everything else works
without it. When the server says an address is another computer, a checkbox
asks for the confirmation; changing the address clears it, so every new
remote address is confirmed on its own. Failures of the test (unreachable, rejected token,
unsupported version, and so on) appear as a warning with a next step, never as
a broken page.

Linked documents appear in the transaction details, and behind a "Dokumente
(n)" button on every confirmed series and contract, so that Paperless is asked
only when the user opens them. Each document shows its title, kind, date, and
number, a "Fehlt in Paperless" mark, a link to open it in Paperless, and a
button to remove the link. A number and a kind link a new one. While Paperless
is off or not set up, a neutral notice replaces the form and the snapshots
stay visible; while it fails, the notice names the problem.

The area without proof ("Ohne Beleg") filters by category (by default those
that need proof), account, booking period, minimum amount (empty means the
stored default, which a button saves), and income; the filters apply on submit
and travel in the request body. Each row opens the transaction details, where
receipts are suggested and linked, or marks the transaction as needing no
proof after asking for a reason. The details show such a mark with its reason
and undo it. Below, contracts and series without a contract document each
offer their documents to link one. The category manager ticks "Braucht Beleg"
when adding or editing a category and names it in the list.

The backup area asks for the passphrase twice and checks its length before it
asks the server. The answer must be a file of the expected type and name; it is
saved through a temporary object URL, and the passphrase fields are emptied.
Restoring is a command, because without the keyring entry the app cannot start.

Every response is checked against a decoder (`api/schema.ts`) before use. Errors
are shown with the name of the file and a next step. Money is formatted from the
integer and `currency_exponent`, without floats.

## Data and keys

| | Everyday use | Demo mode (`--demo`) |
| --- | --- | --- |
| Directory in `$XDG_DATA_HOME` (default `~/.local/share`) | `finance-overview/` | `finance-overview-demo/` |
| Database | `finance-overview.sqlite3` | `demo.sqlite3` |
| Keyring service | `finance-overview` | `finance-overview-demo` |
| Keyring entries | `database-key`, optionally `paperless-token`, `backup-passphrase`, `market-price-key` | the same |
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

- While the app runs, it holds a lock on `.running` in the data directory. A
  second start with the same data and a restore are refused until it ends; the
  operating system releases the lock also when the process is killed.

### Backups

A backup is a SQLCipher 4 database encrypted with a passphrase instead of the
key in the keyring. SQLCipher derives the key from the passphrase (PBKDF2-HMAC-SHA512
with a random salt in the file) and checks every page with an HMAC. So a backup
can be restored on a computer without the keyring entry, and a wrong
passphrase or a damaged file is noticed. The format is plain SQLCipher and
does not depend on this app.

- **Creating** (`storage.backup.create_backup`): `sqlcipher_export` copies the
  database in one read transaction, so the backup holds the committed data of
  one moment while the app keeps running. The file is written to the private
  data directory, read into the response, and deleted. Passphrases have 12 to
  1024 printable characters and are not only spaces
  (`config.BACKUP_*_PASSPHRASE_LENGTH`); they are bound as parameters and never
  logged.
- **Checking** before anything changes: the passphrase opens the file
  (read-only), `cipher_integrity_check`, `integrity_check`, and
  `foreign_key_check` find nothing, the `application_id` is the app's, and the
  schema revision is one this version knows. A newer revision is refused with
  `SchemaTooNew`; an older one is migrated after copying.
- **Restoring** (`storage.backup.restore_backup`), all while holding the
  `.running` lock and the start lock: refuse if the current database has a
  `-journal` or `-wal` file (an unfinished write that the next start would apply
  to the wrong file); take the key from the keyring, or create one if it is
  missing; copy the backup into a new temporary file encrypted with that key;
  migrate it; write it to disk; keep the current database as
  `<database>.before-restore` (a second link to the file; one from an earlier
  restore is replaced); and finally swap the new file in with an atomic rename.
  Any failure before the rename leaves the current database and the keyring as
  they were, and the temporary file is removed.

- **Automatic backups** (`automatic_backups.py`): the settings and the record of
  the runs are kept in the `settings` table (`automatic_backup`,
  `automatic_backup_state`), the passphrase only in the keyring
  (`backup-passphrase`, next to the database key; removed when switched off).
  The launcher's app checks at its start and every
  `config.AUTOMATIC_BACKUP_CHECK_SECONDS` in a background task, and a run is due
  once the interval has passed since the last current backup; a failed run is
  tried again at the next check. A run computes a digest of all tables except
  its own record and writes nothing if it matches the last backup that is still
  in the folder. Otherwise `storage.backup.write_backup_file` writes the backup
  to a hidden `.partial` file (mode `0600`) in the target folder, syncs it, runs
  the checks of a restore on it, renames it to
  `finanzuebersicht-auto-<UTC time>.backup`, and syncs the folder. Then the
  oldest files with exactly that name pattern beyond the number to keep are
  deleted. A failure removes the partial file, leaves earlier backups alone, and
  is recorded as a code (`last_problem`), never with a path. One lock keeps two
  runs apart. The folder must be absolute, outside the repository, and
  writable; one on the same file system as the data is reported.

Encryption protects the file, for example in a backup or on a stolen disk. It
does not protect against programs running as the same user while the keyring is
unlocked: they can read the key.

## Privacy and security

- `scripts/start.sh` may download packages while updating the installation
  (`npm ci`, `uv run`). The running app makes no network requests, with three
  exceptions decided by the owner, all optional, off by default, and from the
  backend only: the user's Paperless-ngx instance (issue 33, see
  [Paperless-ngx](#paperless-ngx)), closing prices from EODHD (issue 85, see
  [Market prices](#market-prices)), and a language model in Ollama on this
  computer (see [Category suggestions](#category-suggestions)). The first two
  are read-only.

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
