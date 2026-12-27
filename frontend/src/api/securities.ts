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

const holding = object({
  account_id: integer,
  symbol: matching(/^[A-Z0-9][A-Z0-9._-]{0,19}$/),
  /** Whether the symbol is a WKN, so that a price needs an ISIN from the user. */
  takes_isin: boolean,
  /** The ISIN that the user entered. */
  isin: nullable(matching(/^[A-Z]{2}[A-Z0-9]{9}\d$/)),
  /** The name from the latest trade. */
  name: nullable(text),
  /** Positions of one security in different currencies stay apart. */
  currency: matching(/^[A-Z]{3}$/),
  currency_exponent: between(0, MAX_EXPONENT),
  /** An exact decimal as text, negative if the history starts too late. */
  quantity: matching(/^-?\d+(\.\d+)?$/),
  /** The cost of what is left, by average cost. */
  invested_minor: integer,
  bought_minor: integer,
  sold_minor: integer,
  /** Proceeds of sales minus the average cost of what they sold; a loss is negative. */
  realized_minor: integer,
  incomplete: boolean,
  /** Securities were transferred in and the user has not entered their cost. */
  cost_missing: boolean,
  last_booking_date: isoDate,
  /** The latest known closing price, an exact decimal as text; null without one. */
  price: nullable(matching(/^\d+(\.\d+)?$/)),
  price_date: nullable(isoDate),
  price_exchange: nullable(matching(/^[A-Z0-9_-]{1,20}$/)),
  /** The currency of the quote if the price was converted. */
  price_converted_from: nullable(matching(/^[A-Z]{3}$/)),
  /** Quantity times price; null without a price or an open position. */
  market_value_minor: nullable(integer),
  /** The value minus the invested money; null while a cost is missing. */
  gain_minor: nullable(integer),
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

const isinAnswer = object({ symbol: text, isin: nullable(text) })

/** The ISIN of a security known by its WKN; null removes it. */
export async function saveIsin(
  symbol: string,
  isin: string | null,
): Promise<void> {
  await request('/api/securities/isin', isinAnswer, {
    ...json({ symbol, isin }),
    method: 'PUT',
  })
}

// The same bound as config.PRICES_MAX_KEY_LENGTH in the backend.
export const MAX_PRICE_KEY_LENGTH = 128

/** Why the last fetch failed. */
const PRICE_PROBLEMS = [
  'keyring_unavailable',
  'prices_key_missing',
  'prices_unreachable',
  'prices_timeout',
  'prices_certificate',
  'prices_redirect',
  'prices_key_rejected',
  'prices_limit_reached',
  'prices_unexpected_status',
  'prices_response_too_large',
  'prices_invalid_response',
] as const

const priceSettings = object({
  enabled: boolean,
  /** Whether the running app fetches prices once a day on its own. */
  daily: boolean,
  /** The key itself never leaves the backend. */
  key_stored: boolean,
  last_success_at: nullable(timestamp),
  last_attempt_at: nullable(timestamp),
  last_problem: nullable(oneOf(PRICE_PROBLEMS)),
})

export type PriceSettings = Decoded<typeof priceSettings>

export interface PriceSettingsChange {
  enabled: boolean
  daily: boolean
  /** Left out to keep the stored key. */
  key?: string
}

export function getPriceSettings(signal?: AbortSignal): Promise<PriceSettings> {
  return request('/api/securities/prices', priceSettings, { signal })
}

export function savePriceSettings(
  change: PriceSettingsChange,
): Promise<PriceSettings> {
  return request('/api/securities/prices', priceSettings, {
    ...json(change),
    method: 'PUT',
  })
}

/** Also switches the connection off, which is useless without a key. */
export function deletePriceKey(): Promise<PriceSettings> {
  return request('/api/securities/prices/key', priceSettings, {
    method: 'DELETE',
  })
}

/** Only the backend talks to the price service; this asks it to. */
export function refreshPrices(): Promise<PriceSettings> {
  return request('/api/securities/prices/refresh', priceSettings, json({}))
}
