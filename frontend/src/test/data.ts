/** Invented API answers for the tests. */

export const accounts = [
  { id: 1, name: 'Girokonto (Test)', type: 'checking' },
  { id: 2, name: 'Karte (Test)', type: 'credit_card' },
]

export function category(
  id: number,
  name: string,
  parent: number | null = null,
) {
  return {
    id,
    name,
    parent_id: parent,
    needs_proof: false,
    transaction_count: 0,
    rule_count: 0,
  }
}

export const categories = [
  category(1, 'Wohnen'),
  category(2, 'Miete', 1),
  category(3, 'Mobilität'),
  category(4, 'Tanken', 3),
]

export function rule(changes: Record<string, unknown> = {}) {
  return {
    id: 5,
    enabled: true,
    category_id: 4,
    conditions: [
      { field: 'counterparty', operator: 'contains', value: 'Tankstelle' },
    ],
    ...changes,
  }
}

export function details(changes: Record<string, unknown> = {}) {
  return {
    amount_minor: -1990,
    currency: 'EUR',
    currency_exponent: 2,
    booking_date: '2026-01-04',
    value_date: null,
    purchase_date: null,
    original_amount_minor: null,
    original_currency: null,
    original_currency_exponent: null,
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
    months: [],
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

export function automaticBackup(changes: Record<string, unknown> = {}) {
  return {
    enabled: false,
    folder: null,
    interval: 'daily',
    keep: 7,
    passphrase_stored: false,
    last_backup_at: null,
    last_backup_file: null,
    current_at: null,
    last_attempt_at: null,
    last_problem: null,
    stale: false,
    same_filesystem: false,
    ...changes,
  }
}

export function coverage(changes: Record<string, unknown> = {}) {
  return {
    account_id: 1,
    last_imported_at: null,
    periods: [],
    gaps: [],
    confirmed_empty: [],
    ...changes,
  }
}

export function item(changes: Record<string, unknown> = {}) {
  return {
    id: 11,
    account_id: 1,
    status: 'booked',
    amount_minor: -1990,
    currency: 'EUR',
    currency_exponent: 2,
    booking_date: '2026-01-04',
    value_date: null,
    purchase_date: null,
    original_amount_minor: null,
    original_currency: null,
    original_currency_exponent: null,
    counterparty_name: 'Buchladen Eselsohr',
    purpose: 'Kartenzahlung\nBestellung 17',
    merchant: null,
    note: null,
    category: null,
    transfer: null,
    kind: null,
    symbol: null,
    security_name: null,
    quantity: null,
    price: null,
    cost_minor: null,
    ...changes,
  }
}

export function found(changes: Record<string, unknown> = {}) {
  return {
    items: [item()],
    matching_count: 1,
    totals: [
      {
        currency: 'EUR',
        currency_exponent: 2,
        income_minor: 0,
        expense_minor: -1990,
        booked_count: 1,
      },
    ],
    pending_count: 0,
    transfer_count: 0,
    asset_movement_count: 0,
    ...changes,
  }
}

export function detail(changes: Record<string, unknown> = {}) {
  return {
    ...item(),
    reversal: false,
    counterparty_iban: 'DE00000000000000000042',
    purpose_lines: ['Kartenzahlung', 'Bestellung 17'],
    end_to_end_reference: 'E2E-1',
    mandate_reference: null,
    creditor_id: null,
    bank_reference: 'B-1',
    transfer_partner: null,
    contract: null,
    proof_exemption: null,
    import_origin: {
      id: 7,
      source_name: 'erfunden.xml',
      source_format: 'camt.052',
      imported_at: '2026-01-10T12:00:00Z',
    },
    ...changes,
  }
}

export function transferSide(
  id: number,
  accountId: number,
  amountMinor: number,
  changes: Record<string, unknown> = {},
) {
  return item({
    id,
    account_id: accountId,
    amount_minor: amountMinor,
    counterparty_name: 'Erika Beispiel',
    purpose: 'Sparrate',
    ...changes,
  })
}

export function suggestion(changes: Record<string, unknown> = {}) {
  return {
    outgoing: transferSide(21, 1, -5000),
    incoming: transferSide(22, 2, 5000),
    certainty: 'ambiguous',
    ...changes,
  }
}

export function linkedTransfer(changes: Record<string, unknown> = {}) {
  const mark = { id: 3, source: 'auto', paired: true }
  return {
    id: 3,
    source: 'auto',
    transactions: [
      transferSide(31, 1, -7000, { transfer: mark }),
      transferSide(32, 2, 7000, { transfer: mark }),
    ],
    ...changes,
  }
}

export function dashboardMonth(
  month: string,
  complete = true,
  currentUntil: string | null = null,
) {
  return {
    month,
    first_day: `${month}-01`,
    last_day: `${month}-28`,
    complete,
    current_until: currentUntil,
  }
}

export function dashboard(changes: Record<string, unknown> = {}) {
  return {
    months: [dashboardMonth('2026-01'), dashboardMonth('2026-02', false)],
    currencies: [
      {
        currency: 'EUR',
        currency_exponent: 2,
        months: [
          {
            income_minor: 250000,
            expense_minor: -41999,
            net_minor: 208001,
            booked_count: 4,
          },
          {
            income_minor: 0,
            expense_minor: -500,
            net_minor: -500,
            booked_count: 1,
          },
        ],
        categories: [
          {
            category_id: 1,
            amounts_minor: [-41299, 0],
            total_minor: -41299,
            booked_count: 2,
            change_minor: 41299,
          },
          {
            category_id: null,
            amounts_minor: [-700, -500],
            total_minor: -1200,
            booked_count: 2,
            change_minor: 200,
          },
        ],
      },
    ],
    gaps: [{ account_id: 1, start: '2026-03-01', end: '2026-03-10' }],
    ...changes,
  }
}

export function netWorth(changes: Record<string, unknown> = {}) {
  return {
    totals: [
      {
        currency: 'EUR',
        currency_exponent: 2,
        total_minor: 107155,
        points: [
          { date: '2026-01-31', total_minor: 120000 },
          { date: '2026-02-28', total_minor: 107155 },
        ],
      },
    ],
    accounts: [
      {
        account_id: 1,
        currency: 'EUR',
        currency_exponent: 2,
        value_minor: 119500,
        as_of: '2026-02-28',
        basis: 'stated',
        incomplete: false,
      },
      {
        account_id: 2,
        currency: 'EUR',
        currency_exponent: 2,
        value_minor: -12345,
        as_of: '2026-02-28',
        basis: 'stated',
        incomplete: false,
      },
    ],
    missing_account_ids: [],
    ...changes,
  }
}

export function series(changes: Record<string, unknown> = {}) {
  return {
    id: 5,
    status: 'confirmed',
    interval: 'monthly',
    basis: 'counterparty',
    currency: 'EUR',
    currency_exponent: 2,
    name: 'Streamfabrik',
    ended: false,
    payment_count: 3,
    first_day: '2026-01-12',
    last_day: '2026-03-12',
    amount_minor: -1299,
    monthly_minor: -1299,
    yearly_minor: -15588,
    next_expected: '2026-04-12',
    missed: 0,
    price_changes: [],
    reasons: [],
    contract: null,
    document_count: 0,
    transactions: [
      item({ id: 53, amount_minor: -1299, booking_date: '2026-03-12' }),
      item({ id: 52, amount_minor: -1299, booking_date: '2026-02-12' }),
      item({ id: 51, amount_minor: -1299, booking_date: '2026-01-12' }),
    ],
    ...changes,
  }
}

export function recurringOverview(changes: Record<string, unknown> = {}) {
  return { series: [], suggestions: [], rejected: [], totals: [], ...changes }
}

export function holding(changes: Record<string, unknown> = {}) {
  return {
    account_id: 3,
    symbol: 'ZZ00INVENT01',
    takes_isin: false,
    isin: null,
    name: 'Invented World ETF',
    currency: 'EUR',
    currency_exponent: 2,
    quantity: '15.5',
    invested_minor: 165000,
    bought_minor: 220000,
    sold_minor: 70000,
    realized_minor: 15000,
    incomplete: false,
    cost_missing: false,
    last_booking_date: '2026-03-10',
    price: null,
    price_date: null,
    price_exchange: null,
    price_converted_from: null,
    market_value_minor: null,
    gain_minor: null,
    ...changes,
  }
}

export function priceSettings(changes: Record<string, unknown> = {}) {
  return {
    enabled: false,
    daily: false,
    key_stored: false,
    last_success_at: null,
    last_attempt_at: null,
    last_problem: null,
    ...changes,
  }
}

export function contract(changes: Record<string, unknown> = {}) {
  return {
    id: 7,
    name: 'Hausrat Beispiel',
    provider: 'Muster Versicherung',
    contract_number: 'VN-0000-1',
    category_id: null,
    start_date: '2025-01-01',
    minimum_term: { count: 24, unit: 'months' },
    renewal: 'fixed',
    renewal_period: { count: 1, unit: 'years' },
    notice_period: { count: 3, unit: 'months' },
    price_minor: null,
    currency: null,
    currency_exponent: null,
    payment_interval: null,
    manual_end_date: null,
    manual_notice_deadline: null,
    status: 'active',
    cancelled_on: null,
    schedule: {
      missing: [],
      end: '2026-12-31',
      deadline: '2026-09-30',
      missed: null,
      term_over: false,
      steps: [
        { kind: 'start', day: '2025-01-01', duration: null, times: null },
        {
          kind: 'minimum_term',
          day: '2026-12-31',
          duration: { count: 24, unit: 'months' },
          times: null,
        },
        {
          kind: 'notice_period',
          day: '2026-09-30',
          duration: { count: 3, unit: 'months' },
          times: null,
        },
      ],
    },
    due_soon: false,
    series: [],
    document_count: 0,
    comparison: {
      status: 'no_price',
      currency: null,
      currency_exponent: null,
      agreed_yearly_minor: null,
      paid_yearly_minor: null,
      difference_yearly_minor: null,
    },
    ...changes,
  }
}

export function contractList(items: unknown[] = [], leadDays = 30) {
  return { items, lead_days: leadDays }
}

export function undoPlan(changes: Record<string, unknown> = {}) {
  return {
    removed: 3,
    kept: 0,
    manual_changes: 0,
    unlinked_contracts: [],
    series_losing_documents: [],
    ...changes,
  }
}

export function documentLink(changes: Record<string, unknown> = {}) {
  return {
    id: 1,
    document_id: 7,
    kind: 'receipt',
    confirmed_at: '2026-04-05T06:07:08Z',
    title: 'Erfundener Beleg',
    document_date: '2026-03-02',
    missing: false,
    url: 'http://127.0.0.1:8010/documents/7/details',
    ...changes,
  }
}

export function documentLinks(
  links: unknown[] = [],
  paperless = 'connected',
) {
  return { links, paperless }
}

export function receiptSuggestion(changes: Record<string, unknown> = {}) {
  return {
    document_id: 7,
    title: 'Erfundene Rechnung',
    document_date: '2026-03-08',
    correspondent: 'Erfundener Laden',
    level: 'amount_counterparty_date',
    criteria: ['amount', 'correspondent'],
    passage: 'Erfundener Laden Summe 49,99 EUR',
    linked_elsewhere: 0,
    url: 'http://127.0.0.1:8010/documents/7/details',
    ...changes,
  }
}

export function suggestions(
  items: unknown[] = [],
  paperless = 'connected',
  windowDays: number | null = 14,
) {
  return { paperless, window_days: windowDays, suggestions: items }
}

export function suggestionSettings(changes: Record<string, unknown> = {}) {
  return {
    excluded_tags: [],
    excluded_document_types: [],
    window_days: 14,
    yearly_window_days: 45,
    ...changes,
  }
}

export function contractSuggestion(changes: Record<string, unknown> = {}) {
  return {
    document_id: 11,
    title: 'Erfundener Versicherungsschein',
    document_date: '2026-02-10',
    correspondent: 'Muster Versicherung',
    criteria: ['correspondent', 'name_in_title'],
    passage: 'Muster Versicherung AG Versicherungsschein Hausrat',
    linked_elsewhere: 0,
    url: 'http://127.0.0.1:8010/documents/11/details',
    ...changes,
  }
}

export function contractSuggestions(
  items: unknown[] = [],
  paperless = 'connected',
) {
  return { paperless, suggestions: items }
}

function missingField() {
  return { status: 'missing', value: null, passages: [] }
}

/** What an invented policy states; fields not given are missing. */
export function documentFields(changes: Record<string, unknown> = {}) {
  return {
    document_id: 11,
    title: 'Erfundener Versicherungsschein',
    fields: {
      contract_number: missingField(),
      start_date: missingField(),
      end_date: missingField(),
      minimum_term: missingField(),
      renewal: missingField(),
      notice_period: missingField(),
      price: missingField(),
      payment_interval: missingField(),
      ...changes,
    },
  }
}

export function categorySuggestions(changes: Record<string, unknown> = {}) {
  return {
    enabled: true,
    state: 'idle',
    done: 0,
    total: 0,
    problem: null,
    open_count: 0,
    unknown_count: 0,
    items: [],
    ...changes,
  }
}
