import Alert from '@mui/material/Alert'
import AlertTitle from '@mui/material/AlertTitle'
import type { ReactNode } from 'react'

import { explain } from './messages'

interface Props {
  /** What the error is about, such as the name of a file. */
  subject: string
  error: unknown
  /** A further step that the user should take first. */
  hint?: string
  action?: ReactNode
  /** A warning if the user only has to add something. */
  severity?: 'error' | 'warning'
}

export default function ErrorAlert({
  subject,
  error,
  hint,
  action,
  severity = 'error',
}: Props) {
  const { message, nextStep } = explain(error)
  return (
    <Alert severity={severity} action={action}>
      <AlertTitle sx={{ overflowWrap: 'anywhere' }}>{subject}</AlertTitle>
      {message} {nextStep} {hint}
    </Alert>
  )
}
