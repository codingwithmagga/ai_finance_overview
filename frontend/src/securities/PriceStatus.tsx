import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import { refreshPrices, type PriceSettings } from '../api/securities'
import { formatDateTime } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'

interface Props {
  settings: PriceSettings
  /** Called after every fetch: prices may have arrived before a problem. */
  onFetched: () => void
}

/** When prices were last fetched, and a button to fetch them now. */
export default function PriceStatus({ settings, onFetched }: Props) {
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function refresh() {
    setRunning(true)
    setError(null)
    try {
      await refreshPrices()
    } catch (failure) {
      setError(failure)
    } finally {
      setRunning(false)
      onFetched()
    }
  }

  if (!settings.enabled) {
    return <Typography variant="body2">{t('securities.prices.off')}</Typography>
  }
  return (
    <Stack spacing={1} sx={{ alignItems: 'flex-start' }}>
      <Typography variant="body2">
        {settings.last_success_at
          ? t('securities.prices.last', {
              time: formatDateTime(settings.last_success_at),
            })
          : t('securities.prices.never')}
      </Typography>
      <Button
        variant="outlined"
        disabled={running}
        onClick={() => void refresh()}
      >
        {running
          ? t('securities.prices.refreshing')
          : t('securities.prices.refresh')}
      </Button>
      {error ? (
        <ErrorAlert
          subject={t('securities.prices.failed')}
          error={error}
          severity="warning"
        />
      ) : (
        settings.last_problem &&
        !running && (
          <Alert severity="warning">
            {t('securities.prices.problem', {
              time: settings.last_attempt_at
                ? formatDateTime(settings.last_attempt_at)
                : '',
              problem: t(`error.${settings.last_problem}.message`),
            })}
          </Alert>
        )
      )}
    </Stack>
  )
}
