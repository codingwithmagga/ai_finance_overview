import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'

import { t } from '../i18n'
import type { FilterForm } from '../transactions/criteria'
import DeadlineSection from './DeadlineSection'
import FigureFilters from './FigureFilters'
import FigureState from './FigureState'
import MonthSection from './MonthSection'
import NetWorthSection from './NetWorthSection'
import { useFigures } from './useFigures'

interface Props {
  /** Opens the transaction list with these filters. */
  onShow: (form: FilterForm) => void
}

export default function DashboardPage({ onShow }: Props) {
  const filters = useFigures()
  const found = filters.figures.value

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('dash.heading')}
      </Typography>
      <NetWorthSection accounts={filters.accounts} />
      <Stack spacing={2} component="section" aria-labelledby="dash-months">
        <Typography variant="h5" component="h2" id="dash-months">
          {t('dash.months.heading')}
        </Typography>
        <Typography variant="body2">{t('dash.description')}</Typography>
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
            <MonthSection
              key={figures.currency}
              figures={figures}
              months={found.months}
              accountId={filters.accountId}
              showCurrency={found.currencies.length > 1}
              onShow={onShow}
            />
          ))}
      </Stack>
      <DeadlineSection />
    </Stack>
  )
}
