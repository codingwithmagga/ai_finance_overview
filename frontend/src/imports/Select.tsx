import TextField from '@mui/material/TextField'
import type { ReactNode } from 'react'

interface Props {
  label: string
  value: string
  onChange: (value: string) => void
  disabled?: boolean
  size?: 'small' | 'medium'
  /** The options. */
  children: ReactNode
}

/** A choice with the browser's own list, which the keyboard operates. */
export default function Select({ onChange, children, ...props }: Props) {
  return (
    <TextField
      {...props}
      select
      fullWidth
      onChange={(event) => onChange(event.target.value)}
      slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
    >
      {children}
    </TextField>
  )
}
