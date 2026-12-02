/** Invented API answers for the tests. */

export const accounts = [
  { id: 1, name: 'Girokonto (Test)', type: 'checking' },
  { id: 2, name: 'Karte (Test)', type: 'credit_card' },
]

export function details(changes: Record<string, unknown> = {}) {
  return {
    amount_minor: -1990,
    currency: 'EUR',
    currency_exponent: 2,
    booking_date: '2026-01-04',
    value_date: null,
    counterparty_name: 'Buchladen Eselsohr',
    counterparty_iban: null,
    purpose: 'Kartenzahlung',
    ...changes,
  }
}

export function entry(
  position: number,
  classification = 'new',
  changes: Record<string, unknown> = {},
) {
  return {
    position,
    classification,
    transaction: details(),
    match: null,
    candidates: [],
    ...changes,
  }
}

export function preview(changes: Record<string, unknown> = {}) {
  return {
    account_id: 1,
    profile_id: null,
    token: 'token-1',
    has_changes: true,
    counts: { new: 1, present: 0, uncertain: 0, pending: 0 },
    replaced_pending: 0,
    balances: [
      {
        report: 1,
        status: 'verified',
        currency: 'EUR',
        currency_exponent: 2,
        difference_minor: 0,
      },
    ],
    notices: [],
    entries: [entry(0)],
    ...changes,
  }
}

export function imported(changes: Record<string, unknown> = {}) {
  return {
    id: 7,
    account_id: 1,
    source_name: 'erfunden.xml',
    source_format: 'camt.052',
    imported_at: '2026-01-10T12:00:00Z',
    transaction_count: 3,
    ...changes,
  }
}

export function coverage(changes: Record<string, unknown> = {}) {
  return {
    account_id: 1,
    last_imported_at: null,
    periods: [],
    gaps: [],
    ...changes,
  }
}
