import Stack from '@mui/material/Stack'

import type { Account } from '../api/accounts'
import { MONTH_CHOICES } from '../api/dashboard'
import { t } from '../i18n'
import Select from '../imports/Select'

interface Props {
  accounts: Account[]
  accountId: string
  onAccountChange: (accountId: string) => void
  months: number
  onMonthsChange: (months: number) => void
}

/** The account and the period that the monthly figures cover. */
export default function FigureFilters({
  accounts,
  accountId,
  onAccountChange,
  months,
  onMonthsChange,
}: Props) {
  return (
    <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
      <Select
        label={t('dash.account')}
        value={accountId}
        onChange={onAccountChange}
      >
        <option value="">{t('dash.account.all')}</option>
        {accounts.map((account) => (
          <option key={account.id} value={account.id}>
            {account.name}
          </option>
        ))}
      </Select>
      <Select
        label={t('dash.months')}
        value={String(months)}
        onChange={(value) => onMonthsChange(Number(value))}
      >
        {MONTH_CHOICES.map((count) => (
          <option key={count} value={count}>
            {t('dash.months.option', { count })}
          </option>
        ))}
      </Select>
    </Stack>
  )
}
