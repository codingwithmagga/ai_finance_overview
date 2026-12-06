import Alert from '@mui/material/Alert'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback } from 'react'

import { listContracts, type Contract } from '../api/contracts'
import { formatDate } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

function line(contract: Contract): string {
  const { deadline, end } = contract.schedule
  return t('dash.deadlines.due', {
    name: contract.name,
    deadline: formatDate(deadline ?? ''),
    end: formatDate(end ?? ''),
  })
}

/**
 * Deadlines within the lead time; nothing if there are none. A passed deadline
 * is no task, so it shows only on the contract itself.
 */
export default function DeadlineSection() {
  const contracts = useRequest(
    useCallback((signal: AbortSignal) => listContracts(signal), []),
  )
  if (contracts.error) {
    return (
      <ErrorAlert subject={t('dash.deadlines.failed')} error={contracts.error} />
    )
  }
  const shown = (contracts.value?.items ?? []).filter(
    (c) => c.status === 'active' && c.due_soon,
  )
  if (shown.length === 0) return null
  return (
    <Stack spacing={1} component="section" aria-labelledby="dash-deadlines">
      <Typography variant="h5" component="h2" id="dash-deadlines">
        {t('dash.deadlines.heading')}
      </Typography>
      {shown.map((contract) => (
        <Alert key={contract.id} severity="info">
          {line(contract)}
        </Alert>
      ))}
    </Stack>
  )
}
