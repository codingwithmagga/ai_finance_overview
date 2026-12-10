import { json, request, requestNoContent } from './client'
import {
  boolean,
  integer,
  list,
  matching,
  nullable,
  object,
  oneOf,
  text,
  type Decoded,
} from './schema'
import { item } from './transactions'

export const INTERVALS = ['weekly', 'monthly', 'quarterly', 'yearly'] as const
export const REASONS = [
  'price_increase',
  'missed',
  'several_contracts',
] as const

const day = matching(/^\d{4}-\d{2}-\d{2}$/)

const series = object({
  /** Zero for a suggestion, which no decision exists for yet. */
  id: integer,
  status: nullable(oneOf(['confirmed', 'rejected'] as const)),
  interval: oneOf(INTERVALS),
  /** What tied the payments together. */
  basis: oneOf(['mandate', 'merchant', 'counterparty'] as const),
  currency: text,
  currency_exponent: integer,
  name: nullable(text),
  ended: boolean,
  payment_count: integer,
  first_day: day,
  last_day: day,
  amount_minor: integer,
  monthly_minor: integer,
  yearly_minor: integer,
  next_expected: nullable(day),
  missed: integer,
  price_changes: list(object({ day, from_minor: integer, to_minor: integer })),
  reasons: list(oneOf(REASONS)),
  /** The contract this series pays for; forgetting the series unlinks it. */
  contract: nullable(object({ id: integer, name: text })),
  /** Linked Paperless documents; forgetting the series removes the links. */
  document_count: integer,
  /** The payments that led here, newest first. */
  transactions: list(item),
})

const overview = object({
  series: list(series),
  suggestions: list(series),
  rejected: list(series),
  /** Active confirmed series, per currency. */
  totals: list(
    object({
      currency: text,
      currency_exponent: integer,
      monthly_minor: integer,
      yearly_minor: integer,
      count: integer,
    }),
  ),
})

export type Series = Decoded<typeof series>
export type Overview = Decoded<typeof overview>
export type Interval = (typeof INTERVALS)[number]
export type Reason = (typeof REASONS)[number]

/** Lets decided series take in new payments, then lists everything. */
export function detectRecurring(signal?: AbortSignal): Promise<Overview> {
  return request('/api/recurring/detect', overview, json({}, signal))
}

export function confirmSeries(transactionIds: number[]): Promise<Series> {
  return request(
    '/api/recurring/series',
    series,
    json({ transaction_ids: transactionIds }),
  )
}

/** Says that these payments are no series; they are not suggested again. */
export function rejectSuggestion(transactionIds: number[]): Promise<void> {
  return requestNoContent(
    '/api/recurring/rejections',
    json({ transaction_ids: transactionIds }),
  )
}

export function setEnded(id: number, ended: boolean): Promise<Series> {
  return request(`/api/recurring/series/${id}`, series, {
    ...json({ ended }),
    method: 'PATCH',
  })
}

/** Moves the payments of `otherId` into the series `id`. */
export function mergeSeries(id: number, otherId: number): Promise<Series> {
  return request(
    `/api/recurring/series/${id}/merge`,
    series,
    json({ series_id: otherId }),
  )
}

/** Takes back a decision; its payments may be suggested again. */
export function forgetSeries(id: number): Promise<void> {
  return requestNoContent(`/api/recurring/series/${id}`, { method: 'DELETE' })
}
