import type { Series } from '../api/recurring'
import { t } from '../i18n'

export function seriesName(series: Series): string {
  return series.name ?? t('recurring.unnamed')
}
