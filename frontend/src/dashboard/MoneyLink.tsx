import Button from '@mui/material/Button'

import { formatMoney } from '../format'
import { t } from '../i18n'

interface Props {
  amountMinor: number
  currency: string
  exponent: number
  /** What the figure is, for the name that screen readers announce. */
  what: string
  onClick: () => void
}

/** An amount that opens the transactions behind it. */
export default function MoneyLink({
  amountMinor,
  currency,
  exponent,
  what,
  onClick,
}: Props) {
  return (
    <Button
      size="small"
      color="inherit"
      onClick={onClick}
      aria-label={`${formatMoney(amountMinor, currency, exponent)}, ${t('dash.show', { what })}`}
      sx={{
        minWidth: 0,
        textDecoration: 'underline',
        fontVariantNumeric: 'tabular-nums',
      }}
    >
      {formatMoney(amountMinor, currency, exponent)}
    </Button>
  )
}
