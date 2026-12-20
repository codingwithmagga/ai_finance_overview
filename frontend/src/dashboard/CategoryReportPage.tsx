import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback } from 'react'

import { listCategories } from '../api/categories'
import { t } from '../i18n'
import type { FilterForm } from '../transactions/criteria'
import { useRequest } from '../useRequest'
import CategorySection from './CategorySection'
import FigureFilters from './FigureFilters'
import FigureState from './FigureState'
import { useFigures } from './useFigures'

interface Props {
  /** Opens the transaction list with these filters. */
  onShow: (form: FilterForm) => void
}

/** Income and expense per category and month. */
export default function CategoryReportPage({ onShow }: Props) {
  const filters = useFigures()
  const categories = useRequest(
    useCallback((signal: AbortSignal) => listCategories(signal), []),
  )
  const found = filters.figures.value

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('dash.categories.heading')}
      </Typography>
      <Typography>{t('dash.categories.description')}</Typography>
      <FigureFilters
        accounts={filters.accounts}
        accountId={filters.accountId}
        onAccountChange={filters.setAccountId}
        months={filters.months}
        onMonthsChange={filters.setMonths}
      />
      <FigureState figures={filters.figures} accounts={filters.accounts} />
      {found &&
        found.months.length > 0 &&
        found.currencies.map((figures) => (
          <CategorySection
            key={figures.currency}
            figures={figures}
            months={found.months}
            categories={categories.value ?? []}
            accountId={filters.accountId}
            showCurrency={found.currencies.length > 1}
            onShow={onShow}
          />
        ))}
    </Stack>
  )
}
