import type { DashboardMonth } from '../api/dashboard'
import { formatDate } from '../format'
import { t } from '../i18n'

/** Whether data is missing, not just days that are still to come. */
export function lacksData(month: DashboardMonth): boolean {
  return !month.complete && month.current_until === null
}

/** What limits the figures of a month; null if nothing does. */
export function monthLimit(month: DashboardMonth): string | null {
  if (month.complete) return null
  return month.current_until === null
    ? `⚠ ${t('dash.incomplete')}`
    : t('dash.currentUntil', { day: formatDate(month.current_until) })
}
