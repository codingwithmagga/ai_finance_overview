import Alert from '@mui/material/Alert'
import { useEffect, useState } from 'react'

import { fetchHealth } from './api/health'
import { t } from './i18n'

type State = 'checking' | 'ready' | 'unreachable'

const SEVERITY = {
  checking: 'info',
  ready: 'success',
  unreachable: 'error',
} as const

export default function HealthStatus() {
  const [state, setState] = useState<State>('checking')

  useEffect(() => {
    const controller = new AbortController()
    fetchHealth(controller.signal).then(
      () => setState('ready'),
      () => {
        if (!controller.signal.aborted) setState('unreachable')
      },
    )
    return () => controller.abort()
  }, [])

  return (
    <Alert
      severity={SEVERITY[state]}
      role={state === 'unreachable' ? 'alert' : 'status'}
    >
      {t(`health.${state}`)}
    </Alert>
  )
}
