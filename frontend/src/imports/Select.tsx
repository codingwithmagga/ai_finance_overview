import TextField from '@mui/material/TextField'
import type { ReactNode } from 'react'

interface Props {
  label: string
  value: string
  onChange: (value: string) => void
  disabled?: boolean
  size?: 'small' | 'medium'
  /** Names the choice for assistive technology only, for example in a table. */
  hideLabel?: boolean
  helperText?: string
  /** The options. */
  children: ReactNode
}

/** A choice with the browser's own list, which the keyboard operates. */
export default function Select({
  onChange,
  children,
  label,
  hideLabel = false,
  ...props
}: Props) {
  return (
    <TextField
      {...props}
      label={hideLabel ? undefined : label}
      select
      fullWidth
      onChange={(event) => onChange(event.target.value)}
      slotProps={{
        select: { native: true },
        inputLabel: { shrink: true },
        htmlInput: hideLabel ? { 'aria-label': label } : undefined,
      }}
    >
      {children}
    </TextField>
  )
}
