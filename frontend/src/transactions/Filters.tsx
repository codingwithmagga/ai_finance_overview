import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import type { Account } from '../api/accounts'
import {
  DIRECTIONS,
  MAX_SEARCH_LENGTH,
  TRANSACTION_STATUSES,
  type Direction,
  type TransactionStatus,
} from '../api/transactions'
import { t } from '../i18n'
import Select from '../imports/Select'
import type { Category } from '../api/categories'
import CategorySelect from '../categories/CategorySelect'
import { problems, type FilterForm } from './criteria'

interface Props {
  accounts: Account[]
  categories: Category[]
  /** What the form starts with and returns to when reset. */
  initial: FilterForm
  onApply: (form: FilterForm) => void
}

export default function Filters({
  accounts,
  categories,
  initial,
  onApply,
}: Props) {
  const [form, setForm] = useState<FilterForm>(initial)
  const found = problems(form)
  const invalid = Object.keys(found).length > 0

  function change<K extends keyof FilterForm>(field: K, value: FilterForm[K]) {
    setForm((previous) => ({ ...previous, [field]: value }))
  }

  function reset() {
    setForm(initial)
    onApply(initial)
  }

  const help = (field: keyof FilterForm, fallback?: string) => {
    const problem = found[field]
    return problem ? t(MESSAGES[problem]) : fallback
  }

  return (
    <form
      aria-label={t('tx.filters')}
      onSubmit={(event) => {
        event.preventDefault()
        if (!invalid) onApply(form)
      }}
    >
      <Stack spacing={2}>
        <Typography variant="h6" component="h2">
          {t('tx.filters')}
        </Typography>
        <TextField
          label={t('tx.filter.text')}
          helperText={t('tx.filter.text.hint')}
          type="search"
          value={form.text}
          onChange={(event) => change('text', event.target.value)}
          slotProps={{ htmlInput: { maxLength: MAX_SEARCH_LENGTH } }}
          fullWidth
        />
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
          <Select
            label={t('tx.filter.account')}
            value={form.accountId}
            onChange={(value) => change('accountId', value)}
          >
            <option value="">{t('tx.filter.account.all')}</option>
            {accounts.map((account) => (
              <option key={account.id} value={account.id}>
                {account.name}
              </option>
            ))}
          </Select>
          <CategorySelect
            label={t('tx.filter.category')}
            categories={categories}
            value={form.categoryId}
            onChange={(value) => change('categoryId', value)}
            empty={t('tx.filter.category.all')}
            extra={{ value: 'none', label: t('tx.filter.category.none') }}
          />
          <Select
            label={t('tx.filter.status')}
            value={form.status}
            onChange={(value) =>
              change('status', value as '' | TransactionStatus)
            }
          >
            <option value="">{t('tx.filter.status.all')}</option>
            {TRANSACTION_STATUSES.map((status) => (
              <option key={status} value={status}>
                {t(`tx.status.${status}`)}
              </option>
            ))}
          </Select>
          <Select
            label={t('tx.filter.direction')}
            value={form.direction}
            onChange={(value) => change('direction', value as '' | Direction)}
          >
            <option value="">{t('tx.filter.direction.all')}</option>
            {DIRECTIONS.map((direction) => (
              <option key={direction} value={direction}>
                {t(`tx.filter.direction.${direction}`)}
              </option>
            ))}
          </Select>
          <Select
            label={t('tx.filter.transfer')}
            value={form.transfer}
            onChange={(value) =>
              change('transfer', value as FilterForm['transfer'])
            }
          >
            <option value="">{t('tx.filter.transfer.all')}</option>
            <option value="only">{t('tx.filter.transfer.only')}</option>
            <option value="none">{t('tx.filter.transfer.none')}</option>
          </Select>
        </Stack>
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
          <TextField
            label={t('tx.filter.from')}
            type="date"
            value={form.from}
            onChange={(event) => change('from', event.target.value)}
            slotProps={{ inputLabel: { shrink: true } }}
            fullWidth
          />
          <TextField
            label={t('tx.filter.to')}
            type="date"
            value={form.to}
            onChange={(event) => change('to', event.target.value)}
            error={Boolean(found.to)}
            helperText={help('to')}
            slotProps={{ inputLabel: { shrink: true } }}
            fullWidth
          />
          <TextField
            label={t('tx.filter.min')}
            value={form.min}
            onChange={(event) => change('min', event.target.value)}
            error={Boolean(found.min)}
            helperText={help('min')}
            slotProps={{ htmlInput: { inputMode: 'decimal' } }}
            fullWidth
          />
          <TextField
            label={t('tx.filter.max')}
            value={form.max}
            onChange={(event) => change('max', event.target.value)}
            error={Boolean(found.max)}
            helperText={help('max')}
            slotProps={{ htmlInput: { inputMode: 'decimal' } }}
            fullWidth
          />
          <TextField
            label={t('tx.filter.currency')}
            value={form.currency}
            onChange={(event) => change('currency', event.target.value)}
            error={Boolean(found.currency)}
            helperText={help('currency', t('tx.filter.currency.hint'))}
            slotProps={{ htmlInput: { maxLength: 3 } }}
            fullWidth
          />
        </Stack>
        <Stack direction="row" spacing={2}>
          <Button type="submit" variant="contained" disabled={invalid}>
            {t('tx.filter.apply')}
          </Button>
          <Button type="button" onClick={reset}>
            {t('tx.filter.reset')}
          </Button>
        </Stack>
      </Stack>
    </form>
  )
}

const MESSAGES = {
  amount: 'tx.filter.amount.invalid',
  currency: 'tx.filter.currency.invalid',
  period: 'tx.filter.period.invalid',
  range: 'tx.filter.amount.range',
} as const
