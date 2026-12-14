/** What the user has chosen so far when setting up a CSV profile. */

import type {
  CsvProfile,
  DateFormat,
  DecimalSeparator,
  Inspection,
} from '../api/csv'

export const OPTIONAL_COLUMNS = [
  'value_date',
  'counterparty_name',
  'counterparty_iban',
  'end_to_end_reference',
  'mandate_reference',
  'creditor_id',
  'bank_reference',
  'account_iban',
  'purchase_date',
] as const

export type OptionalColumn = (typeof OPTIONAL_COLUMNS)[number]
export type AmountKind = CsvProfile['amount']['kind']
export const AMOUNT_KINDS: AmountKind[] = ['signed', 'indicator', 'split']
/** For exports without a currency column. All are known to the server. */
export const FIXED_CURRENCIES = [
  'EUR',
  'CHF',
  'CZK',
  'DKK',
  'GBP',
  'NOK',
  'PLN',
  'SEK',
  'USD',
]

/** A column is empty until it is chosen: nothing is guessed. */
export interface Draft {
  booking_date: string
  optional: Record<OptionalColumn, string>
  purpose: string[]
  /** Credit cards: the amount and currency of the purchase. Both or neither. */
  originalAmount: string
  originalCurrency: string
  dateFormat: DateFormat
  decimalSeparator: DecimalSeparator
  amountKind: AmountKind
  amount: string
  positiveIsOutgoing: boolean
  indicator: string
  outgoing: string
  incoming: string
  debit: string
  credit: string
  /** Empty if the whole export has one currency. */
  currencyColumn: string
  currencyCode: string
  statusColumn: string
  booked: string
  pending: string
  /** For exports with further tables or summaries below the rows. */
  endsAtBlankRow: boolean
}

export const emptyDraft: Draft = {
  booking_date: '',
  optional: {
    value_date: '',
    counterparty_name: '',
    counterparty_iban: '',
    end_to_end_reference: '',
    mandate_reference: '',
    creditor_id: '',
    bank_reference: '',
    account_iban: '',
    purchase_date: '',
  },
  purpose: [],
  originalAmount: '',
  originalCurrency: '',
  // The formats that German banks use.
  dateFormat: 'DD.MM.YYYY',
  decimalSeparator: ',',
  amountKind: 'signed',
  amount: '',
  positiveIsOutgoing: false,
  indicator: '',
  outgoing: '',
  incoming: '',
  debit: '',
  credit: '',
  currencyColumn: '',
  currencyCode: 'EUR',
  statusColumn: '',
  booked: '',
  pending: '',
  endsAtBlankRow: false,
}

function amountRule(draft: Draft): CsvProfile['amount'] | null {
  const { amount: column, indicator, debit, credit } = draft
  const outgoing = draft.outgoing.trim()
  const incoming = draft.incoming.trim()
  switch (draft.amountKind) {
    case 'signed':
      return column
        ? {
            kind: 'signed',
            column,
            positive_is_outgoing: draft.positiveIsOutgoing,
          }
        : null
    case 'indicator':
      return column &&
        indicator &&
        column !== indicator &&
        outgoing &&
        incoming &&
        outgoing.toLowerCase() !== incoming.toLowerCase()
        ? { kind: 'indicator', column, indicator, outgoing, incoming }
        : null
    case 'split':
      return debit && credit && debit !== credit
        ? { kind: 'split', debit, credit }
        : null
  }
}

/** Pending rows hold a word in place of the date; every date means booked. */
export function statusIsBookingDate(draft: Draft): boolean {
  return (
    Boolean(draft.statusColumn) && draft.statusColumn === draft.booking_date
  )
}

/** The profile, or null while something is still missing or contradicts. */
export function toProfile(
  draft: Draft,
  header: string[],
  settings: Pick<Inspection, 'encoding' | 'delimiter' | 'sheet'>,
): CsvProfile | null {
  const amount = amountRule(draft)
  const status = draft.statusColumn
    ? {
        column: draft.statusColumn,
        booked: statusIsBookingDate(draft) ? null : draft.booked.trim(),
        pending: draft.pending.trim(),
      }
    : null
  if (
    !draft.booking_date ||
    !amount ||
    (status && status.booked?.toLowerCase() === status.pending.toLowerCase()) ||
    // Both or neither, and only next to an amount with a sign.
    Boolean(draft.originalAmount) !== Boolean(draft.originalCurrency) ||
    (draft.originalAmount && amount.kind !== 'signed')
  ) {
    return null
  }
  const optional = Object.fromEntries(
    OPTIONAL_COLUMNS.map((name) => [name, draft.optional[name] || null]),
  ) as Record<OptionalColumn, string | null>
  return {
    sheet: settings.sheet,
    encoding: settings.encoding,
    delimiter: settings.delimiter,
    header,
    date_format: draft.dateFormat,
    decimal_separator: draft.decimalSeparator,
    columns: {
      ...optional,
      booking_date: draft.booking_date,
      purpose: draft.purpose,
      original_amount: draft.originalAmount || null,
      original_currency: draft.originalCurrency || null,
    },
    amount,
    currency: draft.currencyColumn
      ? { column: draft.currencyColumn }
      : { code: draft.currencyCode },
    status,
    ends_at_blank_row: draft.endsAtBlankRow,
  }
}
