---
paths:
  - "frontend/src/**/*.ts"
  - "frontend/src/**/*.tsx"
---

# Frontend rules

- Use functional React components and hooks. Keep state local, and derive
  values instead of duplicating them.
- Use explicit types at API and component boundaries. Avoid `any`.
- Keep API calls in the API client. Treat response JSON as `unknown` and
  validate its shape before use.
- Keep financial calculations in the backend. The frontend formats minor units
  for display and never adds up floats.
- Never load assets, fonts, or scripts from another host.
- Do not put transaction data in browser storage, URLs, or console output.
- Show income and expense by more than color, for example with a sign. Give
  charts a text or table alternative.
- Keep UI text in the translation layer, German by default.
- Test user-visible behavior with accessible roles, labels, and text.
- After frontend changes, run the tests, linter, and build from `frontend/`.
