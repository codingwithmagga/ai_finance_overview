# Project specification

This document describes the intended product. Most of it is not built yet; the
GitHub issues hold the steps and their acceptance criteria.

## Goal

A local web app for one person that imports bank statement files, categorizes
transactions, and evaluates income, expenses, fixed costs, and subscriptions.

## Principles

- Everything stays on the user's computer: no cloud service, telemetry, or CDN.
  Two connections to other services are optional and off by default: the user's own Paperless-ngx
  instance, and EODHD for the closing prices of held securities, which learns
  their ISINs (for Bitcoin and Ether the ticker) but no quantities or amounts.
- Categories and values suggested from contract documents come from transparent
  rules. The one use of AI is optional and off by default: a language model in
  Ollama on the user's own computer suggests categories for transactions that no
  rule covers. The user confirms each suggestion.
- The app is read-only towards banks: no payments, no bank credentials.
- The repository is public and holds code and invented data only.

## Out of scope for now

Direct bank access (such as FinTS), live and historical market prices, portfolio
performance over time, currency conversion of amounts, taxes, multiple users, a mobile app,
and network access.

## Supported sources

| Source | Import format |
| --- | --- |
| Current account | camt.052, CSV as a fallback |
| Credit card | CSV or spreadsheet export, with a bank profile |
| Securities account | CSV export of the broker, with a profile that ships with the app (Trade Republic, the trades and transfers of comdirect, and Bitstamp; more follow one at a time) |
| Savings account (Tagesgeldkonto) | camt.052, CSV as a fallback |
| Settlement account | CSV export, with a bank profile |
| Building savings account | CSV or spreadsheet with a profile, written by the user from the statements of the building society (booking date, value date, signed amount, text; a fixed currency is enough) |

A building savings account also holds the terms of its contract (contract sum,
tariff, start, credit interest rate, and the rating figure with its day). Its
balance is never typed in: it is the sum of the booked transactions, which is
right only if the imports reach back to the start of the contract.

PDF and MT940 files are not supported. Spreadsheets are read as `.xlsx` only.

CSV files and the sheets of spreadsheets are read with profiles that the user sets up by mapping the columns of
a file. A file is recognized by its column names; the app never guesses between
several profiles.

## Weekly workflow

1. Export roughly the last 30 days. Overlapping periods are intended.
2. Drop the files into the app.
3. Check the preview: new, already present, uncertain, pending.
4. Confirm the import. Every import can be undone.
5. Categorize new transactions, optionally creating a rule.

## Domain rules

- **Money** is an integer number of minor units plus a currency, never a float.
  Different currencies are never added up. Security quantities are exact
  decimals.
- **Duplicates:** a usable bank reference wins. Otherwise a fingerprint of
  account, date, amount, currency, counterparty, purpose, and end-to-end
  reference applies, counted per occurrence: if a file holds three identical
  transactions and the database two, exactly one is added. Uncertain matches go
  to the user and are never discarded silently.
- **Pending** transactions never count towards totals and are replaced by the
  next import of the account.
- **Balances:** if a file states opening and closing balances, they must add up,
  or it cannot be imported. Without them the preview says that they cannot be
  checked.
- **Coverage:** each account shows its last import and the periods that imports
  cover. Days between them are reported as gaps. A gap that nothing was booked
  in can be confirmed as empty; it then counts as covered until the user
  withdraws the confirmation. The user can also state until when an account is
  current, if nothing was booked after its last import.
- **Backups** are encrypted with a passphrase. Besides a download, the app can
  write them on its own into a folder of the user, check each one, and keep a
  chosen number.
- **Accounts** can be renamed, change their type where their transactions mean
  the same, and be deleted with everything imported into them after a preview
  and an explicit confirmation.
- **Undo** removes what only that import added; transactions that a later import
  holds too stay.
- **Own transfers** are neither income nor expense. When a credit card is
  settled, only the individual purchases count.
- **Securities:** deposits, withdrawals, purchases, and sales move assets and
  are neither income nor expense. Dividends and interest are income; fees and
  taxes are expenses. Holdings are shown by quantity and invested money, and
  with their value and gain once a closing price was fetched. The net worth uses
  that value, and the invested money for holdings without a price, each marked as
  what it is, and counts the cash of the account as the sum of its bookings. A transaction type
  that the profile does not know stops the import.
- **Categories:** a manual assignment wins, then the category of the contract
  that the payment's series pays for, then the first matching rule, otherwise
  the transaction is uncategorized. Categorizing a payment by hand gives an
  uncategorized contract its category.
- **Recurring payments** are grouped by the merchant of a purchase through a
  payment service, else by creditor ID and mandate, else by counterparty, at weekly, monthly, quarterly, or yearly intervals. The user
  confirms or rejects each suggestion.
- **Contracts** hold their terms as the user enters them: start, minimum term,
  renewal, and notice period. The app computes the next possible end and the
  last day on which notice must arrive, shows how, and never guesses a missing
  term. A confirmed series without a contract can become one: the form starts
  with name, provider, category, price, and interval from the bank data and
  leaves the terms empty. Deadlines within a lead time appear on the start page and can be
  exported as a calendar file without private values. Nothing is ever sent to a
  provider, and the dates are an aid, not legal advice. With the optional
  Paperless connection, the app suggests documents of the provider as contract
  documents and reads the terms a linked one states, each with its passage;
  the user confirms every value, and values entered by hand are replaced only
  when chosen. A contract works fully without Paperless and without documents.
