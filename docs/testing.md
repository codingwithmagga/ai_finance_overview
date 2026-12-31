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

The tests cover the camt.052 parser (both versions, batches, reversals, balances,
encodings, error locations, entity attacks, archive bombs, and size limits; the
fixtures are in `tests/fixtures/camt052/`), the CSV parser (encodings, byte order
marks, preambles, quoted line breaks, German and other number and date formats,
sign rules, ambiguous values with their row and column, empty files, changed
headers, pending rows marked in the booking date column, rows that end at a
blank row above a second table, and limits; the files are built by `tests/csv_documents.py`), CSV
profiles and imports through them, including switching between CSV and
camt.052, duplicate detection, the import
pipeline from file to database (overlapping files, identical purchases,
uncertain matches, pending to booked, balance mismatch, failed and simultaneous
confirmations, undo after a later overlapping import, request limits; the files
are built by `tests/camt_documents.py`), exact money parsing, the migrations
(from an empty database, with existing data, reverted, failed, and compared with
the models), the database constraints, the accounts API (type changes allowed and refused, terms removed with the building savings type, the summary, deletion with its preview, a token that no longer fits after a later import, a rename, or a change by hand, transfers and series losing the deleted side, and importing the files again), the demo data, the transaction list (filters and their combinations, search with umlauts and special characters, per-currency totals without pending entries, sorting, page boundaries, invalid requests, no search terms in logs or responses, details, and notes across repeated imports and undo), the categories (two levels, unique names, deletion with a replacement, moving with subcategories, transactions, and rules, and refused for a taken name or a wrong parent, merging with its preview: transactions, manual decisions, rules in their order, and contracts moving to the target, subcategories moved or joined by name, the warning about proof no longer needed, refused targets, and a token that no longer fits after a change), the rules (conditions with case, umlauts, spaces, amounts, direction, and account; invalid conditions; rule order; manual assignments that survive every rule change, reordering, deletion, and later imports; re-application; the preview; bulk assignment; filters by category and the inbox; undo with manual assignments), the sixth and seventh migrations with existing transactions, transfers (IBAN evidence, certain, ambiguous, and unconfirmed pairs, equal amounts on one day, dates inside and outside the window, one-sided transfers, manual linking, unlinking and rejecting that are remembered, totals and filters without transfers, undo and re-import leaving no broken links), the dashboard (months and their window, income and expense without pending entries and transfers, currencies kept apart, categories with subcategories, refunds, uncategorized amounts, account selection, invalid requests, complete and incomplete months, gaps, building savings accounts left out of both, and the eighth migration with existing transactions), the net worth (the newest stated balance and the newest import on one day, building savings as the sum of their booked transactions, securities at their invested money and marked incomplete, at their market value from the first price on, with the age of the oldest price, holdings without a price or with one in another currency kept apart at cost, sold holdings without a row of their own, the cash of a securities account as the sum of its bookings, marked incomplete below zero and replaced by a stated balance, accounts without a value, totals per currency with their history, undo of the import with the balance), the app factory, the security headers, the Host and
Origin checks, error responses and logs, encrypted storage (missing and wrong
key, unavailable keyring, file modes, demo separation, rolled-back schema
changes), covered periods and gaps (the month that the user names for a monthly export, up to the day before the import; stating until when an account is current; confirming days of a gap as empty, refusing
imported or already confirmed days, withdrawing, later imports), the launcher (including the loopback binding and browser opening), the
double-click scripts (with stand-ins for `npm` and `uv`), and the privacy guard.
The guard tests create temporary Git repositories and show that a tracked
statement file is rejected.

The credit card tests cover the Excel reader (text, date, and number cells, sparse rows, a preamble, sheets, invalid cells with their row and column, entity and archive attacks, and the limits; the files are built by `tests/xlsx_documents.py`), the purchase date and the original amount (foreign currency, refunds, fees, cash withdrawals, repeated and identical rows), settlements as suggested transfers (full and partial; the unit rules are in `test_transfer_matching.py`), profiles for sheets, and the ninth migration with existing transactions.

The recurring payment tests cover the detection without a database (all four intervals, weekends, month ends, price changes, pauses, several contracts with one provider, mandates, merchants of purchases through a payment service, currencies kept apart, frequent irregular purchases, input order), costs, price changes, missed payments and cancellation reasons, and the API with the database (suggestions that name their payments, purchases through a payment service that are no subscription and subscriptions through one named by their merchant, decisions that survive new imports and imports of the same file, rejected suggestions that do not return, ending, merging, taking back, refused requests, pending entries, income and transfers left out, the file to database path through camt.052, undo, and the demo data); the tenth migration is tested with existing transactions. The frontend tests of the page also cover collapsing confirmed and rejected series (count in the heading, expanded state, suggestions kept open) and remembering it in the browser without payment data.

The securities tests cover transfers of securities (their quantity, the cost that the user enters, what a missing one marks, and undo), the comdirect profile (direction by the sign of the quantity, decimal points and commas, unclear values with row and column, detection by the title, and no cash in the net worth; the files are built by `tests/comdirect_documents.py`), the Bitstamp profile (trades, movements of money and coins, rounded fees, unclear rows with row and column, and from file to holdings and cash; the files are built by `tests/bitstamp_documents.py`), and the Trade Republic profile of the broker CSV parser (types, fee and tax parts, reversals, exact quantities, unknown types, and every unclear value with its row and column; the files are built by `tests/broker_documents.py`), the holdings without a database (exact quantities, average cost, the realized result, partial sales, rounding, reversals, incomplete histories), securities accounts from file to database (income and expense, totals and filters, the dashboard, savings plans that are no recurring payments, repeated and overlapping imports, identical rows, undo, deposits as transfers, trades never as transfers, holdings per currency and account, unknown types, and the account type), and the eleventh and twelfth migrations with existing transactions.

The ISIN tests cover the check digit, a WKN that gets its price through the entered ISIN (never sent itself), changing and removing it, one request for a security at two banks, undo and repeated imports, and refused values.

The twenty-seventh migration is tested with existing accounts and terms, and reverting savings accounts to settlement accounts.

The market price tests run against a stand-in on the loopback interface (`tests/fake_prices.py`); `tests/conftest.py` makes any attempt to reach the real service fail. They cover what is sent, exact prices, unusable listings and the choice between them, refused, invalid, oversized, and slow answers, the key in the keyring only, which holdings are asked for, value and gain, cryptocurrencies (unfinished and filled days, conversion with the rate of the day, a missing rate), prices kept after a failure, and when the daily fetch is due.

The category suggestion tests run against a stand-in for Ollama on the loopback interface (`tests/fake_local_model.py`); `tests/conftest.py` makes any attempt to reach the real one fail. They cover the client (one label per entry, unusable, oversized, and slow answers, other statuses, missing and cloud models), the question (IBANs and long numbers taken out, bounded text, merchants, grouping, clear labels, too many categories), and the API (off by default, one suggestion per payee and nothing assigned, no amounts or dates sent, confirming, rejecting, rules and deleted categories, new categories, cancelling, switching off, failures without private text in the log).

The building savings tests cover a hand-written CSV without quotes and with a fixed currency read through a profile and imported once, the balance as the sum of the booked transactions (pending entries left out, currencies kept apart, undo), the terms (saving, changing, clearing, an empty tariff, unknown accounts and other account types, invalid contract sums, rates, rating figures without their day and days without their figure, long or control-character tariffs, dates out of range, unknown fields, nothing changed by a refused request), interest as income, fees as expense, and deposits as transfers, the computed balance in the net worth over time, the twenty-first migration (existing data, references that still hold after rebuilding `accounts`, reverting to settlement accounts, the constraints of the terms, terms that go with their account), and a migration that fails because it would leave a broken reference.

The contract tests cover term ends and deadlines without a database (month ends, leap years, notice periods in days, weeks, months, and years, many and daily renewals, mixed units, the deadline day itself, passed deadlines that move on and stay visible as missed, contracts that end or run on indefinitely, own dates, cancelled and ended contracts, and every missing term), the API with the database (incomplete and complete contracts, the derivation, the lead time, invalid input and prices, categories and their deletion, linking confirmed series only and each to one contract, the price comparison per year and across currencies, ended, taken back, and merged series, the contract each series names, payments of a linked series that cannot be rejected, and the contracts an undo would unlink), the contract category for its payments (rules lose and manual decisions win; changes, unlinking, taking back, new and merged payments; the category a contract takes from its payments), the rule preview with contract payments, the thirteenth and fourteenth migrations and their constraints, the fifteenth migration with renamed and existing categories, the sixteenth migration with missing and existing categories, the seventeenth migration with renamed, taken, and new names, and the demo contracts. The frontend tests cover the page, the form, the dialog with its refusals, deleting after a confirmation, the lead time, the calendar file (format, folding, escaping, no private values by default, dates across a year end), and the deadlines on the dashboard; the recurring and import tests cover the contract named on a series, the question before taking it back, and the contracts listed before an undo.

The backup tests cover the round trip, also on a computer without the keyring entry, the passphrase encryption independent of the key, consistency with an open write, a wrong passphrase, damaged, truncated, empty, missing, and foreign files, a backup of a newer and of an older schema, a restore while the app runs and under a claim the caller holds (refused when released or for other data), an unfinished write of the current database, interruptions at each step of a restore, the backup API with invalid passphrases, and the restore command of the launcher (no passphrase prompt while the app runs, no app start during the prompt). The automatic backup tests cover the settings (off without passphrase, the passphrase only in the keyring and removed when switched off, refused folders, an unavailable keyring), a backup that restores on a computer without the keyring entry, no second file without changes, a forced run, rotation that never touches other files, an unwritable or missing folder, a full disk, a failed check, a lost passphrase, partial files, due and stale runs, the API, and the schedule at the start of the app.

The Paperless tests run against a stand-in on the loopback interface with invented documents (`tests/fake_paperless.py`), never against a real instance. They cover addresses (loopback names and IP addresses, base paths, refused forms, the confirmation of another computer, plain HTTP to it), certificate verification, the request headers, the version and document count, rejected tokens, missing permissions, wrong paths, unsupported API versions (status and header), redirects that are not followed, other statuses, malformed headers and bodies, deep nesting, oversized bodies with and without a length, timeouts, an unreachable instance, the token in the keyring only and never in responses, the database, errors, or logs, a new address that removes the token, no request while disabled or without a token, an unavailable keyring, and the Origin check. The document link tests cover the snapshot of a document (fields and checksum, no content, missing date or checksum, unknown and malformed documents, strict dates), which linked documents still exist (in bounded pieces, none asked without links, answers with documents not asked for), the eighteenth migration and its constraints (one target, one link per document and target, removal with the target), links to transactions, series, and contracts, several per target and per document, refusals (missing target, invalid number or kind, no connection, failing instance, duplicate), removing without a connection, snapshots while Paperless is off or failing, missing documents that are marked and kept, links that survive later imports, rules, and detection, the undo that asks first and lists series that would lose their documents, taking back a series and deleting a contract, backups with links, and no titles or tokens in the logs. The frontend tests cover the list, opening in a new tab, the missing mark, the notices, linking, removing, refused links and addresses, the documents of a series and a contract on request, the questions before taking back a series and deleting a contract, and the series listed before an undo.

The receipt suggestion tests cover the rules without network (amounts in German and English notation, with and without thousands separators, negative and zero-decimal and three-decimal currencies, amounts inside larger numbers, the search text, names with case, accents, punctuation, and legal forms, the window and its last days, excluded tags and document types, names in the text only without a correspondent, remembered correspondents, foreign amounts, the bounded passage, and the ranking with ties), the client against the stand-in (searches with bounded results and a larger answer, quoted phrases, malformed and too many results, names in pieces, names not asked for, tags page by page, too many and endless pages), the nineteenth migration and its constraints, and the API (a matching receipt first, an excluded statement and document type, both searches in the window, documents outside it or matching by date only, the yearly window, configured windows, the purchase date, foreign card payments, thousands separators, rejections that do not return, confirmed suggestions that become links and remember the correspondent, remembered correspondents ranked first and searched, documents linked elsewhere, no Paperless, a failing instance, no date, refused requests, the settings and their limits, the choices, and no content or names in the logs). The frontend tests cover the criteria and the passage, document text shown as plain text, weaker matches and documents linked elsewhere, linking and rejecting, the notices without Paperless and without a date, a response of the wrong shape, linking from the transaction details, and the settings (choosing exclusions, stored ones while Paperless is off, invalid windows, a failed save).

The contract document tests cover the extraction rules without network (every field of an invented policy with its passage, single-line and bounded passages, fields that are not stated, conflicting and repeated dates, dates in several forms with OCR errors, impossible dates, two-digit years and dates far from their label, terms, notice periods, renewals and their conflicts, prices with and without a currency or interval, payment deadlines and fees that are no contract terms, contract numbers, upper case and line breaks, the bound of the text, many conflicting values, and a long text without labels) and the API against the stand-in (settings for contract tags and document types apart from the receipt settings, suggestions by correspondent and name without amount or date window, the ranking, chosen tags and types that narrow every search and are checked again, excluded statements, linked documents, documents linked elsewhere, no Paperless, a failing instance, a name without words, field values of a linked document, missing and ambiguous fields, nothing saved, a link required, failing, malformed, foreign, and oversized documents, a long document read in part, nothing in the logs, contracts without a Paperless connection, and a contract that leaves the list without proof once a contract document is linked). The frontend tests cover the suggestions with their criteria and plain-text passage, linking that opens the values, empty fields chosen and entered ones only on request, what is already entered, missing and ambiguous values, saving only the chosen values, cancelling, the values of a document already linked, a document that states nothing new, a response of the wrong shape, the notice without Paperless, taking over values into the form (`documentFields.test.ts`), and the settings for contract documents.

The missing proof tests cover the flag on categories (off by default, kept when renaming), the list (only categories that need proof and their subcategories, a category filter with subcategories, pending entries, transfers, and income left out, income on request, an inclusive minimum in minor units per currency with rounding up, the configured default, account and period filters combined, sorting and pages, invalid requests), transactions that leave the list with a link or an exemption and return when it is undone, documents of a series or its contract that cover its payments, exemptions (reason, replacement, manual change, refusals, removal with the transaction), contracts and series without a contract document (one entry per contract and its series, receipts that do not count, ended and rejected series and ended contracts left out), the list without a Paperless connection, nothing private in the logs, and the twentieth migration and its constraints. The frontend tests cover the page (the default request, the notice without marked categories, filters in the body, an invalid minimum, saving the default, sorting, marking with a reason, the details with their mark and its undo, contracts and series and their documents, empty sections, a response of the wrong shape), the checkbox in the category manager, and the navigation entry.

`tests/conftest.py` replaces the keyring and the data directory in every test.
Storage tests use real SQLCipher files in temporary directories. The real
keyring is covered only by the manual check below.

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
and query by accessible roles and text. `src/test/` holds a stand-in for the API
and invented answers. The tests cover the validation of every response, money and
date formats, the notice while an area's code loads and the request to reload
when it cannot be loaded, and the import page: several files, dropping and choosing them,
account choice without creating one, uncertain matches, balance checks, errors and
invalid responses, undo, coverage warnings with confirming a gap as empty and
withdrawing it, stating until when an account is current, and CSV files with their profiles and
the column mapping. The transaction list tests cover filters sent in the body and not in the URL, totals, pending entries, pages, sorting, empty and failed results, details, and notes; the paging tests cover the page size each list remembers in the browser (only the number, one per list, invalid or blocked storage giving the default). The category tests cover the category list, adding, renaming, deleting with a replacement, merging (the targets offered, the preview, the confirmation, the proof warning, a refused target, a changed preview, and a preview of the wrong shape), rules (order, switching off, deleting, the preview before saving, invalid conditions, collapsing the section with its count and remembering it in the browser without rule data), category filters, the inbox, bulk assignment, the category choice in each row with the rule it then offers, top-level categories with subcategories left out of the category choices but kept in the filter, and the reason shown in the details, also for a contract.

The credit card tests cover the mapping of a sheet, the pairing of original amount and currency, and the display of the original amount and the purchase date.

The securities tests cover the notice about a missing cost (entering it is part of the transaction tests), entering, removing, and refusing the ISIN of a security known by its WKN, holdings per account with exact quantities and money, currencies and accounts kept apart, the warning for an incomplete history, closed positions, the empty state, failed requests, wrong response shapes, and the display of trades in the transaction list and its details.

The accounts page tests cover the list with imports and transactions, creating an account and a failed creation, renaming and changing the type, the types that are offered, the warning about the terms, a refused change, the deletion preview, confirming and cancelling, a deletion refused because the account changed, and a preview of the wrong shape.

The building savings tests cover the computed balance with its day and per currency, the terms and what is not known, the empty state, saving changed terms in the notation of the backend, the checks of the form before any request, a refusal of the backend, a response of the wrong shape, and the entry in the navigation.

The backup tests cover the download with its file name, the passphrase checks before any request (too short, only spaces, different), the form submission, unexpected response types and file names, and an unreachable server. The automatic backup tests cover switching on with a folder and a passphrase that is never sent back, keeping a stored passphrase, the checks before saving, a refused folder, warnings about a failed run, a stale backup and the same disk, a run on request, and an answer of the wrong shape.

The category suggestion tests cover the notice while they are off, the progress of a run, cancelling, assigning (also another category), rejecting, starting a rule, the rest beyond ten, failures, an answer of the wrong shape, and the settings of the local model.

The settings tests cover the Paperless connection: off by default with its notice, saving the address and the token (which is never shown and is left out when the field stays empty), the note that a new address removes the token, the confirmation of another computer, the refusal of plain HTTP, the test with version and document count, a test only of saved settings, each kind of failure as a notice, removing the token, and responses of the wrong shape.

The dashboard tests cover the net worth (the total, each account's value with its basis and day, the cost of securities marked as no market value, holdings with and without a price in rows of their own, a securities account split into holdings and cash with a note on where the cash comes from, accounts without a value, the history that opens on request, its independence of the account choice, and values without a basis refused), the monthly table that opens on request and the chart with the figures of a hovered month, incomplete months, gaps, the figures by category on their own page with uncategorized amounts, the filters that a figure sends to the transaction list, one section per currency, the account and period choice, empty data, and a response of the wrong shape.

## Manual check: import page

jsdom does not move the focus, so check in the built app in demo mode with
invented files that the whole import works with the keyboard: choose a decision,
open a section, confirm, and undo; create an account on the accounts page; for a CSV file map the
columns, choose a profile, and delete it.

## Manual check: transaction list

In the built app in demo mode, check with the keyboard that searching, opening
the details, saving a note, and closing the dialog with Escape work, and that
the address does not change while searching. Choose another page size, switch to
another page and back, and reload: the list keeps the size, and the transfers
list keeps its own.

## Manual check: categories and rules

In the built app in demo mode, check with the keyboard that a rule can be
created with its preview, reordered, switched off, and deleted, that a category
can be deleted only after choosing a replacement, that a category can be moved
with **Verschieben** and by dragging it onto another one, that a category can be
merged into another only after its preview and a confirmation, and that a
category can be set in the transaction details and closed with Escape. Collapse
and expand the rules with the keyboard and check that this survives a reload. A
new demo database comes with rules; delete the demo directory (see Development)
to get it.

## Manual check: transfers

In the built app in demo mode, check with the keyboard that the transfers area
finds the pairs, that a pair can be unlinked and is not found again, that two
selected transactions can be linked in the list, and that a single transaction
can be marked as a transfer in its details. An older demo database gets its
links when the area is opened.

## Manual check: areas

After `npm run build`, check that it prints no chunk size warning. In the built
app in demo mode, open every area with the keyboard and check in the browser's
network view that the code of an area loads when it first opens and that every
request goes to `127.0.0.1`.

## Manual check: dashboard

In the built app in demo mode, check with the keyboard that the account and
period choices work, that the history and the monthly table open and close, and
that a figure (Enter on an amount) opens the transaction list with a matching
total. Rest the pointer on a month of the bar chart: its figures must match the
table. Open "Nach Kategorie" and check the same choices there. Check a narrow window (no horizontal page scroll;
the category table scrolls inside itself, and the hover box stays inside the
chart) and both color schemes. A new demo
database comes with one stated balance per account; delete the demo directory
(see Development) to get it.

## Manual check: credit card

In the built app in demo mode, search the transaction list for `Invented Store`: the purchases in dollars show the booked amount and `ursprünglich -100,00 $`, and their details the purchase date. Drop an invented `.xlsx` file (build one with `tests/xlsx_documents.py`) and check with the keyboard that the mapping dialog offers the sheet instead of encoding and delimiter, that saving needs the original amount and its currency together, and that the preview shows the original amount. A new demo database comes with these purchases; delete the demo directory (see Development) to get it.

## Manual check: securities

In the built app in demo mode, open the securities area: the demo depot shows one
holding with quantity, invested money, and an invented price with value and gain.
It says that fetching prices is off. In the settings, switching it on without a
key must be refused. Do not enter a real key in demo mode. The transaction list
(search `Invented World ETF`) shows the savings plan purchases with their kind
and quantity, and their totals leave them out with a note. Dropping an invented
Trade Republic export (build one with `tests/broker_documents.py`) into a
securities account must show its rows in the preview; a file with a card
payment must be refused with the line and column of that row. A new demo
database comes with the trades; delete the demo directory (see Development) to
get it.

## Manual check: Paperless settings

In the built app in demo mode, check with the keyboard that the settings area
shows the Paperless section as off, that saving an invented remote address such
as `https://paperless.invalid` asks for the confirmation, and that the test
button stays disabled until the changes are saved. Do not connect to a real
instance; the backend tests use a stand-in.

## Manual check: missing proof

In the built app in demo mode, tick "Braucht Beleg" for a category with
payments, open "Ohne Beleg", and check with the keyboard that the filters
apply, that "Kein Beleg nötig" asks for a reason and removes the row, and that
the details undo it. Switch Paperless off: the list must still load.

## Manual check: no external requests

Build and start the app, open it with the browser's network view, and reload.
Every request must go to `127.0.0.1`.

## Manual check: keyring and demo mode

After changing storage or key handling, start `uv run finance-overview --demo`
twice from `backend/`. Both starts must succeed, and
`~/.local/share/finance-overview-demo/demo.sqlite3` must not begin with
`SQLite format 3`.

## CI

`.github/workflows/ci.yml` runs the privacy guard, the backend checks, and the
frontend checks for pull requests and for pushes to `main`. End-to-end tests are
out of scope for now.
