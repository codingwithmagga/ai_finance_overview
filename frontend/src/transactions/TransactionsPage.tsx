import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useMemo, useState } from 'react'

import { listAccounts } from '../api/accounts'
import { listCategories, listRules } from '../api/categories'
import { linkTransfer } from '../api/transfers'
import {
  searchTransactions,
  setCategories,
  setCategory,
  type TransactionItem,
  type SortField,
  type SortOrder,
} from '../api/transactions'
import { t } from '../i18n'
import CategorySelect from '../categories/CategorySelect'
import CategorySuggestions from '../categories/CategorySuggestions'
import { categoryPath } from '../categories/conditions'
import RuleDialog, { type RuleStart } from '../categories/RuleDialog'
import ErrorAlert from '../imports/ErrorAlert'
import Pager from '../paging/Pager'
import { pageCount, usePageSize } from '../paging/pageSize'
import { useRequest } from '../useRequest'
import { EMPTY_FORM, toRequest, type FilterForm } from './criteria'
import DetailDialog from './DetailDialog'
import { ruleFrom } from './ruleStart'
import Filters from './Filters'
import Totals from './Totals'
import TransactionList from './TransactionList'

interface Props {
  /** Shows what has no category yet. */
  inbox?: boolean
  /** The filters to start with, for example from a figure of the dashboard. */
  initialForm?: FilterForm
}

const INBOX_FORM: FilterForm = { ...EMPTY_FORM, categoryId: 'none' }

export default function TransactionsPage({
  inbox = false,
  initialForm,
}: Props) {
  const start = inbox ? INBOX_FORM : (initialForm ?? EMPTY_FORM)
  const [applied, setApplied] = useState<FilterForm>(start)
  const [selected, setSelected] = useState<ReadonlySet<number>>(new Set())
  const [target, setTarget] = useState('')
  const [bulkError, setBulkError] = useState<unknown>(null)
  const [bulkDone, setBulkDone] = useState<number | null>(null)
  const [rowError, setRowError] = useState<unknown>(null)
  // After a decision by hand: the rule that would make it automatic.
  const [offer, setOffer] = useState<(RuleStart & { name: string }) | null>(
    null,
  )
  const [makingRule, setMakingRule] = useState(false)
  const [linked, setLinked] = useState(false)
  const [linking, setLinking] = useState(false)
  const [sort, setSort] = useState<SortField>('booking_date')
  const [order, setOrder] = useState<SortOrder>('descending')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = usePageSize('transactions')
  const [opened, setOpened] = useState<number | null>(null)
  // Counts up when a note changed, so that the list is loaded again.
  const [revision, setRevision] = useState(0)

  const accounts = useRequest(
    useCallback((signal: AbortSignal) => listAccounts(signal), []),
  )
  const load = useCallback(
    (signal: AbortSignal) => {
      void revision
      return searchTransactions(
        toRequest(applied, { sort, order, page, page_size: pageSize }),
        signal,
      )
    },
    [applied, sort, order, page, pageSize, revision],
  )
  const result = useRequest(load)
  const categories = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return listCategories(signal)
      },
      [revision],
    ),
  )
  const rules = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return listRules(signal)
      },
      [revision],
    ),
  )
  const known = accounts.value ?? []
  const knownCategories = useMemo(
    () => categories.value ?? [],
    [categories.value],
  )

  function select(ids: number[], on: boolean) {
    setSelected((previous) => {
      const next = new Set(previous)
      for (const id of ids) {
        if (on) next.add(id)
        else next.delete(id)
      }
      return next
    })
  }

  function reload() {
    setSelected(new Set())
    setRevision((r) => r + 1)
  }

  async function linkSelected() {
    setBulkError(null)
    setBulkDone(null)
    setLinking(true)
    try {
      await linkTransfer([...selected])
      setLinked(true)
      reload()
    } catch (failure) {
      setBulkError(failure)
    }
  }

  async function assign(categoryId: number | null) {
    setBulkError(null)
    setBulkDone(null)
    setLinked(false)
    setLinking(false)
    try {
      const changed = await setCategories([...selected], categoryId)
      setBulkDone(changed)
      setTarget('')
      reload()
    } catch (failure) {
      setBulkError(failure)
    }
  }

  async function categorize(item: TransactionItem, categoryId: number | null) {
    setRowError(null)
    setOffer(null)
    try {
      await setCategory(item.id, categoryId)
      const purposeLine = item.purpose?.split('\n')[0]
      const conditions = ruleFrom({
        counterpartyName: item.counterparty_name,
        purposeLine,
        merchant: item.merchant,
      })
      const name = item.merchant ?? item.counterparty_name ?? purposeLine
      if (categoryId !== null && name && conditions.length > 0) {
        setOffer({ categoryId: String(categoryId), conditions, name })
      }
      // A contract may pass the category on to other rows; keep the selection.
      setRevision((r) => r + 1)
    } catch (failure) {
      setRowError(failure)
    }
  }

  function sortBy(field: SortField) {
    if (field === sort) {
      setOrder(order === 'ascending' ? 'descending' : 'ascending')
    } else {
      setSort(field)
      setOrder(field === 'counterparty' ? 'ascending' : 'descending')
    }
    setPage(1)
  }

  const found = result.value
  const pages = found ? pageCount(found.matching_count, pageSize) : 1
  const filtered = JSON.stringify(applied) !== JSON.stringify(start)

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {inbox ? t('inbox.heading') : t('tx.heading')}
      </Typography>
      {inbox && <Typography>{t('inbox.description')}</Typography>}
      {inbox && (
        <CategorySuggestions
          accounts={known}
          categories={knownCategories}
          revision={revision}
          onChanged={reload}
        />
      )}
      <Filters
        accounts={known}
        categories={knownCategories}
        initial={start}
        onApply={(form) => {
          setApplied(form)
          setSelected(new Set())
          setPage(1)
        }}
      />
      {result.error ? (
        <ErrorAlert subject={t('tx.failed')} error={result.error} />
      ) : null}
      {result.loading && !found && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('tx.loading')}</Typography>
        </Stack>
      )}
      {found && (
        <>
          <Totals result={found} />
          <Typography role="status">
            {t('tx.summary', { count: found.matching_count })}
          </Typography>
          {selected.size > 0 && (
            <Stack
              direction={{ xs: 'column', md: 'row' }}
              spacing={2}
              role="group"
              aria-label={t('tx.bulk.selected', { count: selected.size })}
              sx={{ alignItems: { md: 'center' } }}
            >
              <Typography role="status">
                {t('tx.bulk.selected', { count: selected.size })}
              </Typography>
              <CategorySelect
                leavesOnly
                label={t('tx.bulk.category')}
                categories={knownCategories}
                value={target}
                onChange={setTarget}
                empty={t('category.choose')}
              />
              <Button
                variant="contained"
                disabled={target === ''}
                onClick={() => void assign(Number(target))}
                sx={{ flexShrink: 0 }}
              >
                {t('tx.bulk.apply')}
              </Button>
              <Button onClick={() => void assign(null)} sx={{ flexShrink: 0 }}>
                {t('tx.bulk.automatic')}
              </Button>
              {selected.size <= 2 && (
                <Button
                  onClick={() => void linkSelected()}
                  sx={{ flexShrink: 0 }}
                >
                  {t('tx.bulk.link')}
                </Button>
              )}
            </Stack>
          )}
          {bulkError ? (
            <ErrorAlert
              subject={t(linking ? 'tx.bulk.link.failed' : 'tx.bulk.failed')}
              error={bulkError}
            />
          ) : null}
          {rowError ? (
            <ErrorAlert
              subject={t('detail.category.failed')}
              error={rowError}
            />
          ) : null}
          {offer && (
            <Alert
              severity="info"
              onClose={() => setOffer(null)}
              action={
                <Button color="inherit" onClick={() => setMakingRule(true)}>
                  {t('tx.rule.offer.create')}
                </Button>
              }
            >
              {t('tx.rule.offer', {
                name: offer.name,
                category: categoryPath(
                  knownCategories,
                  Number(offer.categoryId),
                ),
              })}
            </Alert>
          )}
          {linked && <Alert severity="success">{t('tx.bulk.linked')}</Alert>}
          {bulkDone !== null && (
            <Alert severity="success">
              {t('tx.bulk.done', { count: bulkDone })}
            </Alert>
          )}
          {found.items.length === 0 ? (
            <Typography>
              {filtered
                ? t('tx.empty.filtered')
                : inbox
                  ? t('inbox.empty')
                  : t('tx.empty')}
            </Typography>
          ) : (
            <TransactionList
              items={found.items}
              accounts={known}
              categories={knownCategories}
              selected={selected}
              onSelect={select}
              sort={sort}
              order={order}
              onSort={sortBy}
              onOpen={setOpened}
              onCategorize={(item, categoryId) =>
                void categorize(item, categoryId)
              }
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
      {makingRule && offer && (
        <RuleDialog
          categories={knownCategories}
          accounts={known}
          rule={null}
          start={offer}
          onClose={() => setMakingRule(false)}
          onSaved={() => {
            setMakingRule(false)
            setOffer(null)
            setRevision((r) => r + 1)
          }}
        />
      )}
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
    </Stack>
  )
}
