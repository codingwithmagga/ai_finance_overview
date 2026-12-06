import Alert from '@mui/material/Alert'
import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import { listAccounts } from '../api/accounts'
import { listCategories } from '../api/categories'
import { DEFAULT_MONTHS, MONTH_CHOICES, loadDashboard } from '../api/dashboard'
import { formatDate } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import Select from '../imports/Select'
import type { FilterForm } from '../transactions/criteria'
import { useRequest } from '../useRequest'
import BalanceSection from './BalanceSection'
import CurrencySection from './CurrencySection'
import DeadlineSection from './DeadlineSection'

interface Props {
  /** Opens the transaction list with these filters. */
  onShow: (form: FilterForm) => void
}

export default function DashboardPage({ onShow }: Props) {
  const [accountId, setAccountId] = useState('')
  const [months, setMonths] = useState(DEFAULT_MONTHS)

  const accounts = useRequest(
    useCallback((signal: AbortSignal) => listAccounts(signal), []),
  )
  const categories = useRequest(
    useCallback((signal: AbortSignal) => listCategories(signal), []),
  )
  const dashboard = useRequest(
    useCallback(
      (signal: AbortSignal) =>
        loadDashboard(accountId ? [Number(accountId)] : [], months, signal),
      [accountId, months],
    ),
  )
  const known = accounts.value ?? []
  const found = dashboard.value
  const incomplete = found?.months.some((month) => !month.complete) ?? false

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('dash.heading')}
      </Typography>
      <Typography>{t('dash.description')}</Typography>
      <DeadlineSection />
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
        <Select
          label={t('dash.account')}
          value={accountId}
          onChange={setAccountId}
        >
          <option value="">{t('dash.account.all')}</option>
          {known.map((account) => (
            <option key={account.id} value={account.id}>
              {account.name}
            </option>
          ))}
        </Select>
        <Select
          label={t('dash.months')}
          value={String(months)}
          onChange={(value) => setMonths(Number(value))}
        >
          {MONTH_CHOICES.map((count) => (
            <option key={count} value={count}>
              {t('dash.months.option', { count })}
            </option>
          ))}
        </Select>
      </Stack>
      {dashboard.error ? (
        <ErrorAlert subject={t('dash.failed')} error={dashboard.error} />
      ) : null}
      {dashboard.loading && !found && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('dash.loading')}</Typography>
        </Stack>
      )}
      {found && found.months.length === 0 && (
        <Typography>{t('dash.empty')}</Typography>
      )}
      {found && found.months.length > 0 && (
        <>
          {incomplete && (
            <Alert severity="warning">{t('dash.incomplete.alert')}</Alert>
          )}
          {found.gaps.length > 0 && (
            <Stack spacing={0.5}>
              <Typography variant="h6" component="h2">
                {t('dash.gaps.heading')}
              </Typography>
              <ul>
                {found.gaps.map((gap) => (
                  <li key={`${gap.account_id}-${gap.start}`}>
                    {t('dash.gap', {
                      account:
                        known.find((a) => a.id === gap.account_id)?.name ?? '',
                      start: formatDate(gap.start),
                      end: formatDate(gap.end),
                    })}
                  </li>
                ))}
              </ul>
            </Stack>
          )}
          {found.currencies.length > 1 && (
            <Typography variant="body2">{t('dash.currency.note')}</Typography>
          )}
          {found.currencies.map((figures) => (
            <CurrencySection
              key={figures.currency}
              figures={figures}
              months={found.months}
              categories={categories.value ?? []}
              accountId={accountId}
              onShow={onShow}
            />
          ))}
          <BalanceSection
            series={found.balances}
            accounts={known}
            onShow={onShow}
          />
        </>
      )}
    </Stack>
  )
}
