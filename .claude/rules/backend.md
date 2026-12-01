---
paths:
  - "backend/**/*.py"
---

# Backend rules

- Use Python 3.12+, FastAPI, Pydantic, and SQLAlchemy. Add type annotations to
  public functions and important internal APIs.
- Keep route handlers focused on HTTP concerns. Put domain behavior in
  application modules; add no layer or abstraction without a concrete need.
- Keep parsers pure: bytes in, normalized records or an explicit error out. No
  database, network, or account lookup inside a parser.
- Keep matching and duplicate logic independent of the file format.
- Represent money as integer minor units plus currency, and parse through
  `Decimal`. Store security quantities as exact decimals.
- Distinguish booking date, value date, and import time. Do not convert bank
  dates through time zones; store technical timestamps in UTC.
- Return explicit, stable error responses. Never include private values in
  errors or logs.
- Change the schema only through migrations, and test each migration. Run them
  with `storage.schema` on the engine from `storage.database.open_database`.
- Use pytest with plain `assert`, small fixtures, and parametrization. Cover
  edge and error cases with invented data only.
- After backend changes, run the tests and linters from `backend/` as listed in
  `docs/testing.md`.
