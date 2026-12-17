import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import {
  listBuildingSavings,
  type BuildingSavings,
} from '../api/buildingSavings'
import { formatDate, formatMoney, formatQuantity, formatSum } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import TermsDialog from './TermsDialog'

/** Building savings accounts with their terms; the backend computes the balance. */
export default function BuildingSavingsPage() {
  const [revision, setRevision] = useState(0)
  const [editing, setEditing] = useState<BuildingSavings | null>(null)
  const result = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return listBuildingSavings(signal)
      },
      [revision],
    ),
  )
  const list = result.value

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('savings.heading')}
      </Typography>
      <Typography>{t('savings.description')}</Typography>
      {result.error ? (
        <ErrorAlert subject={t('savings.failed')} error={result.error} />
      ) : null}
      {result.loading && !list && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('savings.loading')}</Typography>
        </Stack>
      )}
      {list && list.length === 0 && <Typography>{t('savings.none')}</Typography>}
      {list?.map((savings) => (
        <SavingsCard
          key={savings.account_id}
          savings={savings}
          onEdit={() => setEditing(savings)}
        />
      ))}
      {editing && (
        <TermsDialog
          savings={editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            setRevision((r) => r + 1)
          }}
        />
      )}
    </Stack>
  )
}

function SavingsCard({
  savings,
  onEdit,
}: {
  savings: BuildingSavings
  onEdit: () => void
}) {
  const unknown = t('savings.unknown')
  const terms: [string, string][] = [
    [
      t('savings.field.sum'),
      savings.contract_sum_minor !== null &&
      savings.contract_sum_currency !== null &&
      savings.contract_sum_exponent !== null
        ? formatSum(
            savings.contract_sum_minor,
            savings.contract_sum_currency,
            savings.contract_sum_exponent,
          )
        : unknown,
    ],
    [t('savings.field.tariff'), savings.tariff ?? unknown],
    [
      t('savings.field.start'),
      savings.contract_start ? formatDate(savings.contract_start) : unknown,
    ],
    [
      t('savings.field.rate'),
      savings.interest_rate !== null
        ? t('savings.rate', { rate: formatQuantity(savings.interest_rate) })
        : unknown,
    ],
    [
      t('savings.field.rating'),
      savings.rating_figure !== null && savings.rating_date !== null
        ? t('savings.rating', {
            figure: formatQuantity(savings.rating_figure),
            date: formatDate(savings.rating_date),
          })
        : unknown,
    ],
  ]

  return (
    <Paper
      component="section"
      aria-label={savings.name}
      variant="outlined"
      sx={{ p: 2 }}
    >
      <Stack spacing={2}>
        <Typography variant="h5" component="h2">
          {savings.name}
        </Typography>
        <Stack spacing={0.5}>
          <Typography variant="h6" component="h3">
            {t('savings.balance')}
          </Typography>
          {savings.balances.length === 0 && (
            <Typography>{t('savings.balance.none')}</Typography>
          )}
          {savings.balances.map((balance) => (
            <Typography key={balance.currency} sx={{ fontSize: '1.25rem' }}>
              {formatMoney(
                balance.balance_minor,
                balance.currency,
                balance.currency_exponent,
              )}
            </Typography>
          ))}
          {savings.last_booking_date && (
            <Typography variant="body2">
              {t('savings.balance.asOf', {
                date: formatDate(savings.last_booking_date),
              })}
            </Typography>
          )}
        </Stack>
        <dl
          aria-label={t('savings.terms', { account: savings.name })}
          style={{ margin: 0 }}
        >
          {terms.map(([label, value]) => (
            <Stack key={label} direction="row" spacing={1}>
              <Typography component="dt" sx={{ fontWeight: 'bold' }}>
                {label}:
              </Typography>
              <Typography component="dd" sx={{ m: 0 }}>
                {value}
              </Typography>
            </Stack>
          ))}
        </dl>
        <div>
          <Button
            variant="outlined"
            onClick={onEdit}
            aria-label={t('savings.edit.label', { account: savings.name })}
          >
            {t('savings.edit')}
          </Button>
        </div>
      </Stack>
    </Paper>
  )
}
