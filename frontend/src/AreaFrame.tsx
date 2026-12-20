import Alert from '@mui/material/Alert'
import Typography from '@mui/material/Typography'
import { Component, Suspense, type ReactNode } from 'react'

import { t } from './i18n'

interface Props {
  children: ReactNode
}

interface State {
  failed: boolean
}

/**
 * Catches an area whose code could not be loaded, for example because the app
 * was rebuilt while the page stayed open, and says how to recover.
 */
class LoadFailure extends Component<Props, State> {
  state: State = { failed: false }

  static getDerivedStateFromError(): State {
    return { failed: true }
  }

  render() {
    if (this.state.failed) {
      return <Alert severity="error">{t('area.failed')}</Alert>
    }
    return this.props.children
  }
}

/** Shows an area whose code is loaded on first use. */
export default function AreaFrame({ children }: Props) {
  return (
    <LoadFailure>
      <Suspense
        fallback={<Typography role="status">{t('area.loading')}</Typography>}
      >
        {children}
      </Suspense>
    </LoadFailure>
  )
}
