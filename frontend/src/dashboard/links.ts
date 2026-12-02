import type { DashboardMonth } from '../api/dashboard'
import { EMPTY_FORM, type FilterForm } from '../transactions/criteria'

/**
 * The filters that list exactly the transactions behind a dashboard figure:
 * booked, no transfers, one currency.
 */
export function figureForm(
  accountId: string,
  currency: string,
  from: string,
  to: string,
  more: Partial<FilterForm> = {},
): FilterForm {
  return {
    ...EMPTY_FORM,
    accountId,
    currency,
    from,
    to,
    status: 'booked',
    transfer: 'none',
    ...more,
  }
}

export function monthForm(
  accountId: string,
  currency: string,
  month: DashboardMonth,
  more: Partial<FilterForm> = {},
): FilterForm {
  return figureForm(accountId, currency, month.first_day, month.last_day, more)
}
