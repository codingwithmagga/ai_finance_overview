import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import {
  confirmEmptyPeriod,
  withdrawEmptyPeriod,
  type Account,
  type EmptyPeriod,
  type Period,
} from '../api/accounts'
import { t } from '../i18n'
import ErrorAlert from './ErrorAlert'
import { range } from './range'

/** Runs one change at a time and keeps its failure until the next try. */
function useChange(onDone: () => void) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function run(change: () => Promise<unknown>) {
    setBusy(true)
    setError(null)
    try {
      await change()
      onDone()
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return { busy, error, run }
}

/** The gaps of one account, each of which the user may confirm as empty. */
export function GapWarning({
  account,
  gaps,
  onDataChanged,
}: {
  account: Account
  gaps: Period[]
  onDataChanged: () => void
}) {
  const { busy, error, run } = useChange(onDataChanged)

  return (
    <Alert severity="warning">
      <Stack spacing={1} sx={{ alignItems: 'flex-start' }}>
        <Typography variant="body2">
          {t('accounts.gap', {
            account: account.name,
            periods: gaps.map(range).join(', '),
          })}
        </Typography>
        <Typography variant="body2">
          {t('accounts.gap.empty.explain')}
        </Typography>
        <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap' }}>
          {gaps.map((gap) => (
            <Button
              key={gap.start}
              size="small"
              variant="outlined"
              color="inherit"
              disabled={busy}
              onClick={() =>
                void run(() => confirmEmptyPeriod(account.id, gap))
              }
            >
              {t('accounts.gap.empty', { period: range(gap) })}
            </Button>
          ))}
        </Stack>
        {error ? (
          <ErrorAlert subject={t('accounts.gap.emptyFailed')} error={error} />
        ) : null}
      </Stack>
    </Alert>
  )
}

/** The periods confirmed as empty, each of which can be withdrawn. */
export function ConfirmedEmpty({
  periods,
  onDataChanged,
}: {
  periods: EmptyPeriod[]
  onDataChanged: () => void
}) {
  const { busy, error, run } = useChange(onDataChanged)

  return (
    <>
      {periods.map((period) => (
        <Stack
          key={period.id}
          direction="row"
          spacing={1}
          sx={{ alignItems: 'center' }}
        >
          <Typography variant="body2" color="text.secondary">
            {t('accounts.empty.confirmed', { period: range(period) })}
          </Typography>
          <Button
            size="small"
            disabled={busy}
            aria-label={t('accounts.empty.withdraw.label', {
              period: range(period),
            })}
            onClick={() => void run(() => withdrawEmptyPeriod(period.id))}
          >
            {t('accounts.empty.withdraw')}
          </Button>
        </Stack>
      ))}
      {error ? (
        <ErrorAlert
          subject={t('accounts.empty.withdrawFailed')}
          error={error}
        />
      ) : null}
    </>
  )
}
