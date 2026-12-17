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
  type Decoded,
} from './schema'

export const MONTH_CHOICES = [6, 12, 24] as const
export const DEFAULT_MONTHS = 12

const currency = matching(/^[A-Z]{3}$/)
const exponent = between(0, 4)

const month = object({
  month: matching(/^\d{4}-\d{2}$/),
  first_day: isoDate,
  last_day: isoDate,
  /** False if imports leave out days of it, or it is not over yet. */
  complete: boolean,
})

const monthTotals = object({
  income_minor: integer,
  expense_minor: integer,
  /** Income plus expense. */
  net_minor: integer,
  booked_count: integer,
})

const categoryRow = object({
  /** A top-level category with its subcategories; null: uncategorized. */
  category_id: nullable(integer),
  amounts_minor: list(integer),
  total_minor: integer,
  booked_count: integer,
  change_minor: nullable(integer),
})

const currencyView = object({
  currency,
  currency_exponent: exponent,
  months: list(monthTotals),
  categories: list(categoryRow),
})

const gap = object({ account_id: integer, start: isoDate, end: isoDate })

const balanceSeries = object({
  account_id: integer,
  currency,
  currency_exponent: exponent,
  /** True: the running sum of a building savings account's transactions. */
  computed: boolean,
  points: list(object({ date: isoDate, balance_minor: integer })),
})

const dashboard = object({
  months: list(month),
  currencies: list(currencyView),
  gaps: list(gap),
  balances: list(balanceSeries),
})

export type DashboardMonth = Decoded<typeof month>
export type MonthTotals = Decoded<typeof monthTotals>
export type CategoryRow = Decoded<typeof categoryRow>
export type CurrencyFigures = Decoded<typeof currencyView>
export type Gap = Decoded<typeof gap>
export type BalanceSeries = Decoded<typeof balanceSeries>
export type Dashboard = Decoded<typeof dashboard>

export function loadDashboard(
  accountIds: number[],
  months: number,
  signal?: AbortSignal,
): Promise<Dashboard> {
  return request(
    '/api/dashboard',
    dashboard,
    json({ account_ids: accountIds, months }, signal),
  )
}
