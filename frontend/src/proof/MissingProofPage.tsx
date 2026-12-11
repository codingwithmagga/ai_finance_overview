import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import CircularProgress from '@mui/material/CircularProgress'
import FormControlLabel from '@mui/material/FormControlLabel'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TableSortLabel from '@mui/material/TableSortLabel'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import { listAccounts } from '../api/accounts'
import { listCategories, listRules, type Category } from '../api/categories'
import {
  MIN_AMOUNT_PATTERN,
  saveProofSettings,
  searchMissingProof,
  type ProofRequest,
  type ProofSortField,
} from '../api/proof'
import type { SortOrder, TransactionItem } from '../api/transactions'
import CategorySelect from '../categories/CategorySelect'
import { categoryPath } from '../categories/conditions'
import { formatDate, formatMoney } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import Select from '../imports/Select'
import Pager from '../paging/Pager'
import { DEFAULT_PAGE_SIZE, pageCount } from '../paging/pageSize'
import DetailDialog from '../transactions/DetailDialog'
import { useRequest } from '../useRequest'
import { ExemptDialog } from './Exemption'
import ObligationSection from './ObligationSection'

interface Form {
  categoryId: string
  accountId: string
  from: string
  to: string
  /** Empty: the configured minimum. */
  minAmount: string
  includeIncome: boolean
}

const EMPTY_FORM: Form = {
  categoryId: '',
  accountId: '',
  from: '',
  to: '',
  minAmount: '',
  includeIncome: false,
}

/** German "50,00" or "50.00" as the plain decimal the backend reads. */
function plainAmount(text: string): string {
  return text.trim().replace(',', '.')
}

function toRequest(
  form: Form,
  paging: Pick<ProofRequest, 'sort' | 'order' | 'page' | 'page_size'>,
): ProofRequest {
  return {
    ...paging,
    ...(form.categoryId && { category_id: Number(form.categoryId) }),
    ...(form.accountId && { account_ids: [Number(form.accountId)] }),
    ...(form.from && { booked_from: form.from }),
    ...(form.to && { booked_to: form.to }),
    ...(form.minAmount.trim() && { min_amount: plainAmount(form.minAmount) }),
    ...(form.includeIncome && { include_income: true }),
  }
}

export default function MissingProofPage() {
  const [form, setForm] = useState<Form>(EMPTY_FORM)
  const [applied, setApplied] = useState<Form>(EMPTY_FORM)
  const [sort, setSort] = useState<ProofSortField>('amount')
  const [order, setOrder] = useState<SortOrder>('descending')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE)
  const [opened, setOpened] = useState<number | null>(null)
  const [exempting, setExempting] = useState<number | null>(null)
  const [revision, setRevision] = useState(0)
  const [savedDefault, setSavedDefault] = useState(false)
  const [settingsError, setSettingsError] = useState<unknown>(null)

  const accounts = useRequest(
    useCallback((signal: AbortSignal) => listAccounts(signal), []),
  )
  const categories = useRequest(
    useCallback((signal: AbortSignal) => listCategories(signal), []),
  )
  const rules = useRequest(
    useCallback((signal: AbortSignal) => listRules(signal), []),
  )
  const result = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return searchMissingProof(
          toRequest(applied, { sort, order, page, page_size: pageSize }),
          signal,
        )
      },
      [applied, sort, order, page, pageSize, revision],
    ),
  )
  const known = accounts.value ?? []
  const knownCategories = categories.value ?? []
  const minAmountValid =
    form.minAmount.trim() === '' ||
    MIN_AMOUNT_PATTERN.test(plainAmount(form.minAmount))
  const noneMarked =
    categories.value !== undefined &&
    !categories.value.some((c) => c.needs_proof)

  function reload() {
    setRevision((r) => r + 1)
  }

  function sortBy(field: ProofSortField) {
    if (field === sort) {
      setOrder(order === 'ascending' ? 'descending' : 'ascending')
    } else {
      setSort(field)
      setOrder('descending')
    }
    setPage(1)
  }

  async function saveDefault() {
    setSettingsError(null)
    setSavedDefault(false)
    try {
      await saveProofSettings(plainAmount(form.minAmount))
      setSavedDefault(true)
      reload()
    } catch (failure) {
      setSettingsError(failure)
    }
  }

  const found = result.value
  const pages = found ? pageCount(found.matching_count, pageSize) : 1

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('proof.heading')}
      </Typography>
      <Typography>{t('proof.description')}</Typography>
      {noneMarked && <Alert severity="info">{t('proof.none_marked')}</Alert>}
      <form
        aria-label={t('proof.filters')}
        onSubmit={(event) => {
          event.preventDefault()
          if (!minAmountValid) return
          setApplied(form)
          setPage(1)
          setSavedDefault(false)
        }}
      >
        <Stack spacing={2}>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
            <CategorySelect
              label={t('proof.filter.category')}
              categories={knownCategories}
              value={form.categoryId}
              onChange={(categoryId) => setForm({ ...form, categoryId })}
              empty={t('proof.filter.category.marked')}
            />
            <Select
              label={t('proof.filter.account')}
              value={form.accountId}
              onChange={(accountId) => setForm({ ...form, accountId })}
            >
              <option value="">{t('proof.filter.account.all')}</option>
              {known.map((account) => (
                <option key={account.id} value={account.id}>
                  {account.name}
                </option>
              ))}
            </Select>
          </Stack>
          <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
            <TextField
              label={t('proof.filter.from')}
              type="date"
              value={form.from}
              onChange={(event) => setForm({ ...form, from: event.target.value })}
              slotProps={{ inputLabel: { shrink: true } }}
              fullWidth
            />
            <TextField
              label={t('proof.filter.to')}
              type="date"
              value={form.to}
              onChange={(event) => setForm({ ...form, to: event.target.value })}
              slotProps={{ inputLabel: { shrink: true } }}
              fullWidth
            />
            <TextField
              label={t('proof.filter.min')}
              value={form.minAmount}
              placeholder={found?.min_amount.replace('.', ',')}
              onChange={(event) =>
                setForm({ ...form, minAmount: event.target.value })
              }
              error={!minAmountValid}
              helperText={
                minAmountValid ? t('proof.filter.min.hint') : t('proof.filter.min.invalid')
              }
              slotProps={{ htmlInput: { inputMode: 'decimal', maxLength: 16 } }}
              fullWidth
            />
          </Stack>
          <FormControlLabel
            control={
              <Checkbox
                checked={form.includeIncome}
                onChange={(event) =>
                  setForm({ ...form, includeIncome: event.target.checked })
                }
              />
            }
            label={t('proof.filter.income')}
          />
          <Stack direction="row" spacing={2}>
            <Button type="submit" variant="contained" disabled={!minAmountValid}>
              {t('proof.filter.apply')}
            </Button>
            <Button
              variant="outlined"
              disabled={!minAmountValid || form.minAmount.trim() === ''}
              onClick={() => void saveDefault()}
            >
              {t('proof.filter.min.save')}
            </Button>
          </Stack>
        </Stack>
      </form>
      {settingsError ? (
        <ErrorAlert subject={t('proof.settings.failed')} error={settingsError} />
      ) : null}
      {savedDefault && (
        <Alert severity="success">{t('proof.settings.saved')}</Alert>
      )}
      <Stack spacing={2} component="section" aria-labelledby="proof-transactions">
        <Typography variant="h5" component="h2" id="proof-transactions">
          {t('proof.transactions.heading')}
        </Typography>
        {result.error ? (
          <ErrorAlert subject={t('proof.failed')} error={result.error} />
        ) : !found ? (
          <Stack direction="row" spacing={1} role="status">
            <CircularProgress size={20} />
            <Typography>{t('proof.loading')}</Typography>
          </Stack>
        ) : (
          <>
            <Typography role="status">
              {t('proof.count', {
                count: found.matching_count,
                min: formatMinimum(found.min_amount),
              })}
            </Typography>
            {found.items.length === 0 ? (
              <Typography>{t('proof.empty')}</Typography>
            ) : (
              <ProofTable
                items={found.items}
                categories={knownCategories}
                sort={sort}
                order={order}
                onSort={sortBy}
                onOpen={setOpened}
                onExempt={setExempting}
              />
            )}
            <Pager
              page={page}
              pages={pages}
              pageSize={pageSize}
              onPage={setPage}
              onPageSize={(size) => {
                setPageSize(size)
                setPage(1)
              }}
            />
          </>
        )}
      </Stack>
      <ObligationSection />
      {opened !== null && (
        <DetailDialog
          transactionId={opened}
          accounts={known}
          categories={knownCategories}
          rules={rules.value ?? []}
          onChanged={reload}
          onClose={() => setOpened(null)}
        />
      )}
      {exempting !== null && (
        <ExemptDialog
          transactionId={exempting}
          onClose={() => setExempting(null)}
          onSaved={() => {
            setExempting(null)
            reload()
          }}
        />
      )}
    </Stack>
  )
}

/** "50.00" as "50,00"; it applies in the currency of each transaction. */
function formatMinimum(amount: string): string {
  return amount.replace('.', ',')
}

function ProofTable({
  items,
  categories,
  sort,
  order,
  onSort,
  onOpen,
  onExempt,
}: {
  items: TransactionItem[]
  categories: Category[]
  sort: ProofSortField
  order: SortOrder
  onSort: (field: ProofSortField) => void
  onOpen: (id: number) => void
  onExempt: (id: number) => void
}) {
  const direction = order === 'ascending' ? 'asc' : 'desc'
  const header = (field: ProofSortField, label: string, align?: 'right') => (
    <TableCell align={align} sortDirection={sort === field ? direction : false}>
      <TableSortLabel
        active={sort === field}
        direction={direction}
        onClick={() => onSort(field)}
      >
        {label}
      </TableSortLabel>
    </TableCell>
  )
  return (
    <TableContainer>
      <Table size="small" aria-labelledby="proof-transactions">
        <TableHead>
          <TableRow>
            {header('booking_date', t('proof.column.date'))}
            <TableCell>{t('proof.column.counterparty')}</TableCell>
            <TableCell>{t('proof.column.category')}</TableCell>
            {header('amount', t('proof.column.amount'), 'right')}
            <TableCell>{t('proof.column.actions')}</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {items.map((item) => {
            const name = item.counterparty_name ?? t('proof.counterparty.none')
            return (
              <TableRow key={item.id}>
                <TableCell>
                  {item.booking_date ? formatDate(item.booking_date) : ''}
                </TableCell>
                <TableCell sx={{ overflowWrap: 'anywhere' }}>{name}</TableCell>
                <TableCell>
                  {item.category
                    ? categoryPath(categories, item.category.category_id)
                    : ''}
                </TableCell>
                <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                  {formatMoney(
                    item.amount_minor,
                    item.currency,
                    item.currency_exponent,
                  )}
                </TableCell>
                <TableCell>
                  <Stack direction="row" spacing={1}>
                    <Button
                      size="small"
                      aria-label={t('proof.find.label', { name })}
                      onClick={() => onOpen(item.id)}
                    >
                      {t('proof.find')}
                    </Button>
                    <Button
                      size="small"
                      aria-label={t('proof.exempt.label', { name })}
                      onClick={() => onExempt(item.id)}
                    >
                      {t('proof.exempt')}
                    </Button>
                  </Stack>
                </TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
    </TableContainer>
  )
}
