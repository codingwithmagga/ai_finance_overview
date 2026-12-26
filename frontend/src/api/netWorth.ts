import { isoDate } from './accounts'
import { request } from './client'
import {
  between,
  boolean,
  integer,
  list,
  matching,
  object,
  oneOf,
  type Decoded,
} from './schema'

const currency = matching(/^[A-Z]{3}$/)
const exponent = between(0, 4)

export const VALUE_BASES = ['stated', 'computed', 'cost', 'market'] as const

const accountValue = object({
  account_id: integer,
  currency,
  currency_exponent: exponent,
  value_minor: integer,
  /**
   * The day of the balance, booking, or trade that the value comes from; for a
   * market value, the day of the oldest price in it.
   */
  as_of: isoDate,
  /**
   * stated: a balance from an imported file; computed: the sum of the bookings
   * of a building savings account, or the cash of a securities account; cost: the invested money of the holdings
   * without a price; market: quantity times the latest closing price.
   */
  basis: oneOf(VALUE_BASES),
  /**
   * The imports start too late. Cost: more was sold than they show; the cash of
   * a securities account: it is below zero.
   */
  incomplete: boolean,
})

const currencyTotal = object({
  currency,
  currency_exponent: exponent,
  total_minor: integer,
  points: list(object({ date: isoDate, total_minor: integer })),
})

const netWorth = object({
  totals: list(currencyTotal),
  accounts: list(accountValue),
  /** Accounts without any known value; they are not part of the totals. */
  missing_account_ids: list(integer),
})

export type AccountValue = Decoded<typeof accountValue>
export type CurrencyTotal = Decoded<typeof currencyTotal>
export type NetWorth = Decoded<typeof netWorth>

export function loadNetWorth(signal?: AbortSignal): Promise<NetWorth> {
  return request('/api/net-worth', netWorth, { signal })
}
