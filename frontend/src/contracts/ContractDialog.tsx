import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import FormGroup from '@mui/material/FormGroup'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import type { Category } from '../api/categories'
import {
  changeContract,
  createContract,
  MAX_TEXT_LENGTH,
  PAYMENT_INTERVALS,
  RENEWALS,
  STATUSES,
  UNITS,
  type Contract,
  type PaymentInterval,
  type Renewal,
  type ContractStatus,
  type Unit,
} from '../api/contracts'
import { detectRecurring, type Series } from '../api/recurring'
import CategorySelect from '../categories/CategorySelect'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import Select from '../imports/Select'
import { seriesName } from '../recurring/names'
import { useRequest } from '../useRequest'
import {
  formOf,
  formOfSeries,
  problems,
  toData,
  type ContractForm,
  type DurationForm,
  type FormProblem,
} from './form'

interface Props {
  /** The contract to edit; none creates a new one. */
  contract?: Contract
  /** A series to prefill a new contract from. */
  series?: Series
  categories: Category[]
  /** Series that pay for other contracts and cannot be chosen. */
  taken: number[]
  onSaved: () => void
  onClose: () => void
}

function problemText(problem: FormProblem | undefined): string | undefined {
  return problem ? t(`contracts.problem.${problem}`) : undefined
}

interface DurationProps {
  label: string
  value: DurationForm
  problem: FormProblem | undefined
  onChange: (value: DurationForm) => void
}

function DurationField({ label, value, problem, onChange }: DurationProps) {
  return (
    <Stack
      direction="row"
      spacing={1}
      role="group"
      aria-label={label}
      sx={{ alignItems: 'flex-start' }}
    >
      <TextField
        label={`${label}: ${t('contracts.field.count')}`}
        value={value.count}
        onChange={(event) => onChange({ ...value, count: event.target.value })}
        error={problem !== undefined}
        helperText={problemText(problem)}
        slotProps={{ htmlInput: { inputMode: 'numeric', maxLength: 5 } }}
        sx={{ flex: 1, minWidth: 0 }}
      />
      <Box sx={{ flex: 1, minWidth: 0 }}>
        <Select
          label={`${label}: ${t('contracts.field.unit')}`}
          value={value.unit}
          onChange={(unit) => onChange({ ...value, unit: unit as Unit })}
        >
          {UNITS.map((unit) => (
            <option key={unit} value={unit}>
              {t(`contracts.unit.${unit}`)}
            </option>
          ))}
        </Select>
      </Box>
    </Stack>
  )
}

export default function ContractDialog({
  contract,
  series,
  categories,
  taken,
  onSaved,
  onClose,
}: Props) {
  const [form, setForm] = useState<ContractForm>(() =>
    series && !contract ? formOfSeries(series) : formOf(contract),
  )
  const [checked, setChecked] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const recurring = useRequest(
    useCallback((signal: AbortSignal) => detectRecurring(signal), []),
  )
  const choosable = (recurring.value?.series ?? []).filter(
    (s) => !taken.includes(s.id),
  )
  const found = checked ? problems(form) : {}

  function change<K extends keyof ContractForm>(key: K, value: ContractForm[K]) {
    setForm((previous) => ({ ...previous, [key]: value }))
  }

  function toggleSeries(id: number, on: boolean) {
    change(
      'seriesIds',
      on ? [...form.seriesIds, id] : form.seriesIds.filter((s) => s !== id),
    )
  }

  async function save() {
    setChecked(true)
    if (Object.keys(problems(form)).length > 0) return
    setSaving(true)
    setError(null)
    try {
      const data = toData(form)
      await (contract ? changeContract(contract.id, data) : createContract(data))
      onSaved()
    } catch (failure) {
      setError(failure)
      setSaving(false)
    }
  }

  const title = contract
    ? t('contracts.dialog.edit')
    : t('contracts.dialog.create')
  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="sm">
      <form
        aria-label={title}
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void save()
        }}
      >
        <DialogTitle>{title}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {error !== null && <ErrorAlert subject={title} error={error} />}
            <TextField
              label={t('contracts.field.name')}
              value={form.name}
              onChange={(event) => change('name', event.target.value)}
              required
              autoFocus
              error={found.name !== undefined}
              helperText={problemText(found.name)}
              slotProps={{ htmlInput: { maxLength: MAX_TEXT_LENGTH } }}
            />
            <TextField
              label={t('contracts.field.provider')}
              value={form.provider}
              onChange={(event) => change('provider', event.target.value)}
              slotProps={{ htmlInput: { maxLength: MAX_TEXT_LENGTH } }}
            />
            <TextField
              label={t('contracts.field.number')}
              value={form.contractNumber}
              onChange={(event) => change('contractNumber', event.target.value)}
              helperText={t('contracts.field.number.hint')}
              slotProps={{ htmlInput: { maxLength: MAX_TEXT_LENGTH } }}
            />
            <CategorySelect
              leavesOnly
              label={t('contracts.field.category')}
              categories={categories}
              value={form.categoryId}
              onChange={(value) => change('categoryId', value)}
              empty={t('contracts.field.category.none')}
            />
            <Typography variant="h6" component="h3">
              {t('contracts.field.terms')}
            </Typography>
            <TextField
              label={t('contracts.field.start')}
              type="date"
              value={form.startDate}
              onChange={(event) => change('startDate', event.target.value)}
              slotProps={{ inputLabel: { shrink: true } }}
            />
            <DurationField
              label={t('contracts.field.minimumTerm')}
              value={form.minimumTerm}
              problem={found.minimumTerm}
              onChange={(value) => change('minimumTerm', value)}
            />
            <Select
              label={t('contracts.field.renewal')}
              value={form.renewal}
              onChange={(value) => change('renewal', value as Renewal | '')}
            >
              <option value="">{t('contracts.field.renewal.unknown')}</option>
              {RENEWALS.map((renewal) => (
                <option key={renewal} value={renewal}>
                  {t(`contracts.renewal.${renewal}`)}
                </option>
              ))}
            </Select>
            {form.renewal === 'fixed' && (
              <DurationField
                label={t('contracts.field.renewalPeriod')}
                value={form.renewalPeriod}
                problem={found.renewalPeriod}
                onChange={(value) => change('renewalPeriod', value)}
              />
            )}
            {form.renewal !== 'none' && (
              <DurationField
                label={t('contracts.field.notice')}
                value={form.noticePeriod}
                problem={found.noticePeriod}
                onChange={(value) => change('noticePeriod', value)}
              />
            )}
            <Typography variant="body2">
              {t('contracts.field.manual')}.{' '}
              {t('contracts.field.manual.hint')}
            </Typography>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
              <TextField
                label={t('contracts.field.manualEnd')}
                type="date"
                value={form.manualEnd}
                onChange={(event) => change('manualEnd', event.target.value)}
                error={found.manualEnd !== undefined}
                helperText={problemText(found.manualEnd)}
                slotProps={{ inputLabel: { shrink: true } }}
                sx={{ flex: 1 }}
              />
              <TextField
                label={t('contracts.field.manualDeadline')}
                type="date"
                value={form.manualDeadline}
                onChange={(event) =>
                  change('manualDeadline', event.target.value)
                }
                error={found.manualDeadline !== undefined}
                helperText={problemText(found.manualDeadline)}
                slotProps={{ inputLabel: { shrink: true } }}
                sx={{ flex: 1 }}
              />
            </Stack>
            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1}>
              <Box sx={{ flex: 1, minWidth: 0 }}>
                <Select
                  label={t('contracts.field.status')}
                  value={form.status}
                  onChange={(value) => change('status', value as ContractStatus)}
                >
                  {STATUSES.map((status) => (
                    <option key={status} value={status}>
                      {t(`contracts.status.${status}`)}
                    </option>
                  ))}
                </Select>
              </Box>
              {form.status === 'cancelled' && (
                <TextField
                  label={t('contracts.field.cancelledOn')}
                  type="date"
                  value={form.cancelledOn}
                  onChange={(event) =>
                    change('cancelledOn', event.target.value)
                  }
                  slotProps={{ inputLabel: { shrink: true } }}
                  sx={{ flex: 1, minWidth: 0 }}
                />
              )}
            </Stack>
            <Typography variant="h6" component="h3">
              {t('contracts.field.payment')}
            </Typography>
            <Stack
              direction={{ xs: 'column', sm: 'row' }}
              spacing={1}
              sx={{ alignItems: { sm: 'flex-start' } }}
            >
              <TextField
                label={t('contracts.field.price')}
                value={form.price}
                onChange={(event) => change('price', event.target.value)}
                error={found.price !== undefined}
                helperText={problemText(found.price)}
                slotProps={{ htmlInput: { inputMode: 'decimal', maxLength: 20 } }}
                sx={{ flex: 2, minWidth: 0 }}
              />
              <TextField
                label={t('contracts.field.currency')}
                value={form.currency}
                onChange={(event) => change('currency', event.target.value)}
                error={found.currency !== undefined}
                helperText={problemText(found.currency)}
                slotProps={{ htmlInput: { maxLength: 3 } }}
                sx={{ flex: 1, minWidth: 0 }}
              />
              <Box sx={{ flex: 2, minWidth: 0 }}>
                <Select
                  label={t('contracts.field.interval')}
                  value={form.paymentInterval}
                  onChange={(value) =>
                    change('paymentInterval', value as PaymentInterval | '')
                  }
                >
                  <option value="">
                    {t('contracts.field.interval.unknown')}
                  </option>
                  {PAYMENT_INTERVALS.map((interval) => (
                    <option key={interval} value={interval}>
                      {t(`contracts.interval.${interval}`)}
                    </option>
                  ))}
                </Select>
              </Box>
            </Stack>
            <FormGroup aria-label={t('contracts.field.series')}>
              <Typography>{t('contracts.field.series')}</Typography>
              {recurring.error ? (
                <ErrorAlert subject={t('recurring.failed')} error={recurring.error} />
              ) : null}
              {recurring.value && choosable.length === 0 && (
                <Typography variant="body2">
                  {t('contracts.field.series.none')}
                </Typography>
              )}
              {choosable.map((series) => (
                <FormControlLabel
                  key={series.id}
                  control={
                    <Checkbox
                      checked={form.seriesIds.includes(series.id)}
                      onChange={(event) =>
                        toggleSeries(series.id, event.target.checked)
                      }
                    />
                  }
                  label={`${seriesName(series)} (${t(`recurring.interval.${series.interval}`)}, ${series.currency})`}
                />
              ))}
            </FormGroup>
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose}>{t('contracts.cancel')}</Button>
          <Button type="submit" variant="contained" disabled={saving}>
            {t('contracts.save')}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  )
}
