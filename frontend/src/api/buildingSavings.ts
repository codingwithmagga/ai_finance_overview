import { isoDate } from './accounts'
import { json, request } from './client'
import {
  between,
  integer,
  list,
  matching,
  nullable,
  object,
  text,
  type Decoded,
} from './schema'

export const MAX_TARIFF_LENGTH = 100

const currency = matching(/^[A-Z]{3}$/)
const exponent = between(0, 4)
const decimal = matching(/^\d+(\.\d+)?$/)

const balance = object({
  currency,
  currency_exponent: exponent,
  balance_minor: integer,
})

const buildingSavings = object({
  account_id: integer,
  name: text,
  contract_sum_minor: nullable(integer),
  contract_sum_currency: nullable(currency),
  contract_sum_exponent: nullable(exponent),
  tariff: nullable(text),
  contract_start: nullable(isoDate),
  /** Percent per year as an exact decimal, such as "0.1". */
  interest_rate: nullable(decimal),
  rating_figure: nullable(decimal),
  rating_date: nullable(isoDate),
  /** Computed from the booked transactions, per currency. */
  balances: list(balance),
  last_booking_date: nullable(isoDate),
})

export type BuildingSavings = Decoded<typeof buildingSavings>
export type SavingsBalance = Decoded<typeof balance>

/** All terms at once; a term that is null is cleared. */
export interface TermsData {
  contract_sum: { amount: string; currency: string } | null
  tariff: string | null
  contract_start: string | null
  interest_rate: string | null
  rating_figure: string | null
  rating_date: string | null
}

export function listBuildingSavings(
  signal?: AbortSignal,
): Promise<BuildingSavings[]> {
  return request('/api/building-savings', list(buildingSavings), { signal })
}

export function saveTerms(
  accountId: number,
  data: TermsData,
): Promise<BuildingSavings> {
  return request(`/api/building-savings/${accountId}`, buildingSavings, {
    ...json(data),
    method: 'PUT',
  })
}
