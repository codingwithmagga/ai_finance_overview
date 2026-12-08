import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useMemo, useState } from 'react'

import type { Account } from '../api/accounts'
import {
  changeRule,
  createRule,
  MAX_CONDITION_TEXT_LENGTH,
  MAX_CONDITIONS,
  previewRule,
  TEXT_OPERATORS,
  type Category,
  type Condition,
  type Rule,
  type RuleDraft,
  type RulePreview,
} from '../api/categories'
import { formatDate, formatMoney } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import Select from '../imports/Select'
import { useRequest, type Requested } from '../useRequest'
import CategorySelect from './CategorySelect'
import {
  categoryPath,
  emptyCondition,
  KINDS,
  toCondition,
  toForm,
  type ConditionForm,
  type Kind,
} from './conditions'

/** What a new rule starts with, such as the values of a transaction. */
export interface RuleStart {
  categoryId: string
  conditions: Condition[]
}

interface Props {
  categories: Category[]
  accounts: Account[]
  /** The rule to edit; without one, a new rule is made. */
  rule: Rule | null
  start?: RuleStart
  onClose: () => void
  onSaved: () => void
}

export default function RuleDialog({
  categories,
  accounts,
  rule,
  start,
  onClose,
  onSaved,
}: Props) {
  const [categoryId, setCategoryId] = useState(
    rule ? String(rule.category_id) : (start?.categoryId ?? ''),
  )
  const [enabled, setEnabled] = useState(rule?.enabled ?? true)
  const [rows, setRows] = useState<ConditionForm[]>(() => {
    const conditions = rule?.conditions ?? start?.conditions ?? []
    return conditions.length > 0 ? conditions.map(toForm) : [emptyCondition()]
  })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)

  const draft = useMemo<RuleDraft | null>(() => {
    const conditions = rows.map(toCondition)
    if (categoryId === '' || conditions.some((c) => c === null)) return null
    return {
      category_id: Number(categoryId),
      conditions: conditions as Condition[],
      enabled,
    }
  }, [rows, categoryId, enabled])

  const ruleId = rule?.id ?? null
  const load = useMemo(
    () =>
      draft
        ? (signal: AbortSignal) => previewRule(draft, ruleId, signal)
        : null,
    [draft, ruleId],
  )
  const preview = useRequest(load)

  function change(index: number, changes: Partial<ConditionForm>) {
    setRows((previous) =>
      previous.map((row, i) => (i === index ? { ...row, ...changes } : row)),
    )
  }

  async function save() {
    if (!draft) return
    setSaving(true)
    setError(null)
    try {
      if (rule) await changeRule(rule.id, draft)
      else await createRule(draft)
      onSaved()
    } catch (failure) {
      setError(failure)
      setSaving(false)
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      fullWidth
      maxWidth="md"
      aria-labelledby="rule-title"
    >
      <DialogTitle id="rule-title">
        {rule ? t('rule.title.edit') : t('rule.title.new')}
      </DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <CategorySelect
            leavesOnly
            label={t('rule.category')}
            categories={categories}
            value={categoryId}
            onChange={setCategoryId}
            empty={t('category.choose')}
          />
          <FormControlLabel
            control={
              <Checkbox
                checked={enabled}
                onChange={(event) => setEnabled(event.target.checked)}
              />
            }
            label={t('rule.enabled')}
          />
          <Typography variant="subtitle1" component="h3">
            {t('rule.conditions')}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {t('rule.hint.text')}
          </Typography>
          {rows.map((row, index) => (
            <ConditionRow
              // Rows have no identity beyond their place.
              key={index}
              number={index + 1}
              row={row}
              accounts={accounts}
              onChange={(changes) => change(index, changes)}
              onRemove={
                rows.length > 1
                  ? () => setRows(rows.filter((_, i) => i !== index))
                  : undefined
              }
            />
          ))}
          <Button
            onClick={() => setRows([...rows, emptyCondition()])}
            disabled={rows.length >= MAX_CONDITIONS}
            sx={{ alignSelf: 'flex-start' }}
          >
            {t('rule.condition.add')}
          </Button>
          <Typography variant="subtitle1" component="h3">
            {t('rule.preview.heading')}
          </Typography>
          <PreviewPanel
            ready={draft !== null}
            preview={preview}
            categories={categories}
            accounts={accounts}
          />
          {error ? (
            <ErrorAlert subject={t('rule.save.failed')} error={error} />
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('rule.cancel')}</Button>
        <Button
          variant="contained"
          disabled={draft === null || saving}
          onClick={() => void save()}
        >
          {saving ? t('rule.saving') : t('rule.save')}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

function ConditionRow({
  number,
  row,
  accounts,
  onChange,
  onRemove,
}: {
  number: number
  row: ConditionForm
  accounts: Account[]
  onChange: (changes: Partial<ConditionForm>) => void
  onRemove?: () => void
}) {
  const isText = !['amount', 'direction', 'account'].includes(row.kind)
  return (
    <Stack
      direction={{ xs: 'column', md: 'row' }}
      spacing={1}
      role="group"
      aria-label={t('rule.condition.group', { number })}
      sx={{ alignItems: { md: 'flex-start' } }}
    >
      <Select
        label={t('rule.condition.kind', { number })}
        value={row.kind}
        onChange={(value) => onChange({ kind: value as Kind })}
      >
        {KINDS.map((kind) => (
          <option key={kind} value={kind}>
            {t(`rule.kind.${kind}`)}
          </option>
        ))}
      </Select>
      {isText && (
        <>
          <Select
            label={t('rule.condition.operator', { number })}
            value={row.operator}
            onChange={(value) =>
              onChange({ operator: value as ConditionForm['operator'] })
            }
          >
            {TEXT_OPERATORS.map((operator) => (
              <option key={operator} value={operator}>
                {t(`rule.operator.${operator}`)}
              </option>
            ))}
          </Select>
          <TextField
            label={t('rule.condition.value', { number })}
            value={row.value}
            onChange={(event) => onChange({ value: event.target.value })}
            slotProps={{
              htmlInput: { maxLength: MAX_CONDITION_TEXT_LENGTH },
            }}
            fullWidth
          />
        </>
      )}
      {row.kind === 'amount' && (
        <>
          <TextField
            label={t('rule.condition.currency', { number })}
            value={row.currency}
            onChange={(event) => onChange({ currency: event.target.value })}
            slotProps={{ htmlInput: { maxLength: 3 } }}
            fullWidth
          />
          <TextField
            label={t('rule.condition.min', { number })}
            value={row.min}
            onChange={(event) => onChange({ min: event.target.value })}
            slotProps={{ htmlInput: { inputMode: 'decimal' } }}
            fullWidth
          />
          <TextField
            label={t('rule.condition.max', { number })}
            value={row.max}
            onChange={(event) => onChange({ max: event.target.value })}
            slotProps={{ htmlInput: { inputMode: 'decimal' } }}
            fullWidth
          />
        </>
      )}
      {row.kind === 'direction' && (
        <Select
          label={t('rule.condition.direction', { number })}
          value={row.direction}
          onChange={(value) =>
            onChange({ direction: value as ConditionForm['direction'] })
          }
        >
          <option value="expense">{t('rule.direction.expense')}</option>
          <option value="income">{t('rule.direction.income')}</option>
        </Select>
      )}
      {row.kind === 'account' && (
        <Select
          label={t('rule.condition.account', { number })}
          value={row.accountId}
          onChange={(value) => onChange({ accountId: value })}
        >
          <option value="">{t('rule.condition.account.choose')}</option>
          {accounts.map((account) => (
            <option key={account.id} value={account.id}>
              {account.name}
            </option>
          ))}
        </Select>
      )}
      {onRemove && (
        <Button
          color="error"
          onClick={onRemove}
          aria-label={t('rule.condition.remove', { number })}
          sx={{ flexShrink: 0 }}
        >
          {t('category.delete')}
        </Button>
      )}
    </Stack>
  )
}

function PreviewPanel({
  ready,
  preview,
  categories,
  accounts,
}: {
  ready: boolean
  preview: Requested<RulePreview>
  categories: Category[]
  accounts: Account[]
}) {
  if (!ready) return <Alert severity="info">{t('rule.incomplete')}</Alert>
  if (preview.error) {
    return (
      <ErrorAlert subject={t('rule.preview.failed')} error={preview.error} />
    )
  }
  const found = preview.value
  if (!found) {
    return (
      <Stack direction="row" spacing={1} role="status">
        <CircularProgress size={20} />
        <Typography>{t('rule.preview.loading')}</Typography>
      </Stack>
    )
  }
  return (
    <Stack spacing={1} role="status" aria-busy={preview.loading}>
      <Typography>
        {t('rule.preview.summary', {
          matching: found.matching_count,
          manual: found.manual_count,
          changed: found.changed_count,
        })}
      </Typography>
      {found.items.length === 0 ? (
        <Typography>{t('rule.preview.none')}</Typography>
      ) : (
        <>
          {found.changed_count > found.items.length && (
            <Typography variant="body2">
              {t('rule.preview.shown', { count: found.items.length })}
            </Typography>
          )}
          <Table size="small" aria-label={t('rule.preview.table')}>
            <TableHead>
              <TableRow>
                <TableCell>{t('column.date')}</TableCell>
                <TableCell>{t('column.account')}</TableCell>
                <TableCell>{t('column.counterparty')}</TableCell>
                <TableCell align="right">{t('column.amount')}</TableCell>
                <TableCell>{t('rule.preview.before')}</TableCell>
                <TableCell>{t('rule.preview.after')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {found.items.map(({ transaction, new_category_id }) => (
                <TableRow key={transaction.id}>
                  <TableCell>
                    {transaction.booking_date
                      ? formatDate(transaction.booking_date)
                      : t('tx.pending.date')}
                  </TableCell>
                  <TableCell>
                    {accounts.find((a) => a.id === transaction.account_id)
                      ?.name ?? t('accounts.unknown')}
                  </TableCell>
                  <TableCell sx={{ overflowWrap: 'anywhere' }}>
                    {transaction.counterparty_name}
                  </TableCell>
                  <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                    {formatMoney(
                      transaction.amount_minor,
                      transaction.currency,
                      transaction.currency_exponent,
                    )}
                  </TableCell>
                  <TableCell>
                    {transaction.category
                      ? categoryPath(
                          categories,
                          transaction.category.category_id,
                        )
                      : t('tx.uncategorized')}
                  </TableCell>
                  <TableCell>
                    {new_category_id !== null
                      ? categoryPath(categories, new_category_id)
                      : t('tx.uncategorized')}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      )}
    </Stack>
  )
}
