import { isoDate } from './accounts'
import { request } from './client'
import {
  between,
  boolean,
  integer,
  list,
  matching,
  nullable,
  object,
  text,
  type Decoded,
} from './schema'

const MAX_EXPONENT = 4

const holding = object({
  account_id: integer,
  symbol: matching(/^[A-Z0-9][A-Z0-9._-]{0,19}$/),
  /** The name from the latest trade. */
  name: nullable(text),
  /** Positions of one security in different currencies stay apart. */
  currency: matching(/^[A-Z]{3}$/),
  currency_exponent: between(0, MAX_EXPONENT),
  /** An exact decimal as text, negative if the history starts too late. */
  quantity: matching(/^-?\d+(\.\d+)?$/),
  /** The cost of what is left, by average cost. No market price is involved. */
  invested_minor: integer,
  bought_minor: integer,
  sold_minor: integer,
  /** Proceeds of sales minus the average cost of what they sold; a loss is negative. */
  realized_minor: integer,
  incomplete: boolean,
  last_booking_date: isoDate,
})

const holdings = object({ holdings: list(holding) })

export type Holding = Decoded<typeof holding>

export function listHoldings(signal?: AbortSignal): Promise<Holding[]> {
  return request(
    '/api/securities/holdings',
    (value) => holdings(value).holdings,
    { signal },
  )
}
