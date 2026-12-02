import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import { listAccounts } from '../api/accounts'
import {
  PAGE_SIZE,
  searchTransactions,
  type SortField,
  type SortOrder,
} from '../api/transactions'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import { EMPTY_FORM, toRequest, type FilterForm } from './criteria'
import DetailDialog from './DetailDialog'
import Filters from './Filters'
import Totals from './Totals'
import TransactionList from './TransactionList'

export default function TransactionsPage() {
  const [applied, setApplied] = useState<FilterForm>(EMPTY_FORM)
  const [sort, setSort] = useState<SortField>('booking_date')
  const [order, setOrder] = useState<SortOrder>('descending')
  const [page, setPage] = useState(1)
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
        toRequest(applied, { sort, order, page }),
        signal,
      )
    },
    [applied, sort, order, page, revision],
  )
  const result = useRequest(load)
  const known = accounts.value ?? []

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
  const pages = found
    ? Math.max(1, Math.ceil(found.matching_count / PAGE_SIZE))
    : 1
  const filtered = JSON.stringify(applied) !== JSON.stringify(EMPTY_FORM)

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('tx.heading')}
      </Typography>
      <Filters
        accounts={known}
        onApply={(form) => {
          setApplied(form)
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
          {found.items.length === 0 ? (
            <Typography>
              {filtered ? t('tx.empty.filtered') : t('tx.empty')}
            </Typography>
          ) : (
            <TransactionList
              items={found.items}
              accounts={known}
              sort={sort}
              order={order}
              onSort={sortBy}
              onOpen={setOpened}
            />
          )}
          <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
            <Button disabled={page <= 1} onClick={() => setPage(page - 1)}>
              {t('tx.page.previous')}
            </Button>
            <Typography>{t('tx.page', { page, pages })}</Typography>
            <Button disabled={page >= pages} onClick={() => setPage(page + 1)}>
              {t('tx.page.next')}
            </Button>
          </Stack>
        </>
      )}
      {opened !== null && (
        <DetailDialog
          transactionId={opened}
          accounts={known}
          onNoteSaved={() => setRevision((r) => r + 1)}
          onClose={() => setOpened(null)}
        />
      )}
    </Stack>
  )
}
