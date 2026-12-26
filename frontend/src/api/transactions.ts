import { isoDate } from './accounts'
import { json, request } from './client'
import {
  between,
  boolean,
  integer,
  list,
  matching,
  nullable,
  object,
  oneOf,
  text,
  timestamp,
  type Decoded,
} from './schema'

const MAX_EXPONENT = 4

export const TRANSACTION_STATUSES = ['booked', 'pending'] as const
export const DIRECTIONS = ['income', 'expense'] as const
export const SORT_FIELDS = ['booking_date', 'amount', 'counterparty'] as const
export const SORT_ORDERS = ['ascending', 'descending'] as const
export const MAX_NOTE_LENGTH = 2000
export const MAX_SEARCH_LENGTH = 200

const currency = matching(/^[A-Z]{3}$/)
const exponent = between(0, MAX_EXPONENT)

export const ASSIGNMENT_SOURCES = ['manual', 'rule', 'contract'] as const
export const TRANSFER_SOURCES = ['auto', 'manual'] as const
export const SECURITY_KINDS = [
  'buy',
  'sell',
  'savings_plan',
  'dividend',
  'interest',
  'deposit',
  'withdrawal',
  'fee',
  'tax',
  'transfer_in',
  'transfer_out',
] as const

const assignment = object({
  category_id: integer,
  source: oneOf(ASSIGNMENT_SOURCES),
  rule_id: nullable(integer),
})

const transfer = object({
  id: integer,
  source: oneOf(TRANSFER_SOURCES),
  /** False if the other account is not imported. */
  paired: boolean,
})

export const item = object({
  id: integer,
  account_id: integer,
  status: oneOf(TRANSACTION_STATUSES),
  amount_minor: integer,
  currency,
  currency_exponent: exponent,
  booking_date: nullable(isoDate),
  value_date: nullable(isoDate),
  purchase_date: nullable(isoDate),
  original_amount_minor: nullable(integer),
  original_currency: nullable(currency),
  original_currency_exponent: nullable(exponent),
  counterparty_name: nullable(text),
  purpose: nullable(text),
  /** A purchase through a payment service: the merchant its purpose names. */
  merchant: nullable(text),
  note: nullable(text),
  category: nullable(assignment),
  /** Set for a transfer between own accounts, which is no income or expense. */
  transfer: nullable(transfer),
  /** Securities accounts only; null for ordinary transactions. */
  kind: nullable(oneOf(SECURITY_KINDS)),
  symbol: nullable(text),
  security_name: nullable(text),
  /** Exact decimals as text. The quantity is signed: what the holding gained. */
  quantity: nullable(text),
  price: nullable(text),
  /** What securities that were transferred in had cost, once entered. */
  cost_minor: nullable(integer),
})

const totals = object({
  currency,
  currency_exponent: exponent,
  income_minor: integer,
  expense_minor: integer,
  booked_count: integer,
})

const result = object({
  items: list(item),
  matching_count: integer,
  totals: list(totals),
  pending_count: integer,
  transfer_count: integer,
  /** Trades, transfers of securities, deposits, and withdrawals, which the totals leave out. */
  asset_movement_count: integer,
})

const detail = object({
  id: integer,
  account_id: integer,
  status: oneOf(TRANSACTION_STATUSES),
  amount_minor: integer,
  currency,
  currency_exponent: exponent,
  booking_date: nullable(isoDate),
  value_date: nullable(isoDate),
  purchase_date: nullable(isoDate),
  original_amount_minor: nullable(integer),
  original_currency: nullable(currency),
  original_currency_exponent: nullable(exponent),
  counterparty_name: nullable(text),
  purpose: nullable(text),
  merchant: nullable(text),
  note: nullable(text),
  category: nullable(assignment),
  transfer: nullable(transfer),
  kind: nullable(oneOf(SECURITY_KINDS)),
  symbol: nullable(text),
  security_name: nullable(text),
  quantity: nullable(text),
  price: nullable(text),
  /** What securities that were transferred in had cost, once entered. */
  cost_minor: nullable(integer),
  transfer_partner: nullable(item),
  /** The contract that its series pays for; it may give the category. */
  contract: nullable(object({ id: integer, name: text })),
  /** Set when the user said that it needs no proof. */
  proof_exemption: nullable(object({ reason: text, exempted_at: timestamp })),
  reversal: boolean,
  counterparty_iban: nullable(text),
  purpose_lines: list(text),
  end_to_end_reference: nullable(text),
  mandate_reference: nullable(text),
  creditor_id: nullable(text),
  bank_reference: nullable(text),
  import_origin: object({
    id: integer,
    source_name: text,
    source_format: text,
    imported_at: timestamp,
  }),
})

export type Assignment = Decoded<typeof assignment>
export type TransferMark = Decoded<typeof transfer>
export type TransactionItem = Decoded<typeof item>
export type CurrencyTotals = Decoded<typeof totals>
export type SearchResult = Decoded<typeof result>
export type TransactionDetail = Decoded<typeof detail>
export type TransactionStatus = (typeof TRANSACTION_STATUSES)[number]
export type SecurityKind = (typeof SECURITY_KINDS)[number]
export type Direction = (typeof DIRECTIONS)[number]
export type SortField = (typeof SORT_FIELDS)[number]
export type SortOrder = (typeof SORT_ORDERS)[number]

/** What the user asked for. Left out or empty means no restriction. */
export interface SearchRequest {
  account_ids?: number[]
  booked_from?: string
  booked_to?: string
  currency?: string
  min_amount?: string
  max_amount?: string
  text?: string
  status?: TransactionStatus
  direction?: Direction
  category_id?: number
  uncategorized?: boolean
  /** Only transfers (true) or none of them (false). */
  transfer?: boolean
  sort: SortField
  order: SortOrder
  page: number
  page_size: number
}

/** A POST, so that search terms never appear in a URL. */
export function searchTransactions(
  criteria: SearchRequest,
  signal?: AbortSignal,
): Promise<SearchResult> {
  return request('/api/transactions/search', result, json(criteria, signal))
}

export function getTransaction(
  id: number,
  signal?: AbortSignal,
): Promise<TransactionDetail> {
  return request(`/api/transactions/${id}`, detail, { signal })
}

export function saveNote(id: number, note: string): Promise<TransactionDetail> {
  return request(`/api/transactions/${id}/note`, detail, {
    ...json({ note }),
    method: 'PUT',
  })
}

/** What transferred securities had cost, as "1234.50"; null removes it. */
export function saveCost(
  id: number,
  cost: string | null,
): Promise<TransactionDetail> {
  return request(`/api/transactions/${id}/cost`, detail, {
    ...json({ cost }),
    method: 'PUT',
  })
}

/** A category decides by hand; null hands the decision back to the rules. */
export function setCategory(
  id: number,
  categoryId: number | null,
): Promise<TransactionDetail> {
  return request(`/api/transactions/${id}/category`, detail, {
    ...json({ category_id: categoryId }),
    method: 'PUT',
  })
}

export function setCategories(
  ids: number[],
  categoryId: number | null,
): Promise<number> {
  return request(
    '/api/transactions/category',
    (value) => object({ changed: integer })(value).changed,
    {
      ...json({ transaction_ids: ids, category_id: categoryId }),
      method: 'PUT',
    },
  )
}
