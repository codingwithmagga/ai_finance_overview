import Alert from '@mui/material/Alert'
import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'

import type { Account } from '../api/accounts'
import type { Dashboard } from '../api/dashboard'
import { formatDate } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import type { Requested } from '../useRequest'
import { lacksData } from './monthNote'

interface Props {
  figures: Requested<Dashboard>
  accounts: Account[]
}

/**
 * Loading, failure, and emptiness of the monthly figures, and what limits
 * them: incomplete months, gaps, and separate currencies.
 */
export default function FigureState({ figures, accounts }: Props) {
  const found = figures.value
  const incomplete = found?.months.some(lacksData) ?? false
  return (
    <>
      {figures.error ? (
        <ErrorAlert subject={t('dash.failed')} error={figures.error} />
      ) : null}
      {figures.loading && !found && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('dash.loading')}</Typography>
        </Stack>
      )}
      {found && found.months.length === 0 && (
        <Typography>{t('dash.empty')}</Typography>
      )}
      {incomplete && (
        <Alert severity="warning">{t('dash.incomplete.alert')}</Alert>
      )}
      {found && found.months.length > 0 && found.gaps.length > 0 && (
        <Stack spacing={0.5}>
          <Typography variant="subtitle1" component="h3">
            {t('dash.gaps.heading')}
          </Typography>
          <ul>
            {found.gaps.map((gap) => (
              <li key={`${gap.account_id}-${gap.start}`}>
                {t('dash.gap', {
                  account:
                    accounts.find((a) => a.id === gap.account_id)?.name ?? '',
                  start: formatDate(gap.start),
                  end: formatDate(gap.end),
                })}
              </li>
            ))}
          </ul>
        </Stack>
      )}
      {found && found.currencies.length > 1 && (
        <Typography variant="body2">{t('dash.currency.note')}</Typography>
      )}
    </>
  )
}
