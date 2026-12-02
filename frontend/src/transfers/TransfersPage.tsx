import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import { listAccounts, type Account } from '../api/accounts'
import type { TransactionItem } from '../api/transactions'
import {
  detectTransfers,
  linkTransfer,
  listTransfers,
  rejectPair,
  TRANSFER_PAGE_SIZE,
  unlinkTransfer,
} from '../api/transfers'
import { formatDate, formatMoney } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

/** Account, date, amount, and counterparty of one side of a transfer. */
function Side({
  item,
  accounts,
}: {
  item: TransactionItem
  accounts: Account[]
}) {
  return (
    <>
      <div>
        {accounts.find((a) => a.id === item.account_id)?.name ??
          t('accounts.unknown')}
      </div>
      <div>
        {item.booking_date ? formatDate(item.booking_date) : null}
        {', '}
        {formatMoney(item.amount_minor, item.currency, item.currency_exponent)}
      </div>
      <Typography variant="caption" sx={{ overflowWrap: 'anywhere' }}>
        {item.counterparty_name}
      </Typography>
    </>
  )
}

function label(item: TransactionItem, accounts: Account[]): string {
  const account =
    accounts.find((a) => a.id === item.account_id)?.name ??
    t('accounts.unknown')
  const amount = formatMoney(
    item.amount_minor,
    item.currency,
    item.currency_exponent,
  )
  return `${account}, ${amount}`
}

export default function TransfersPage() {
  const [page, setPage] = useState(1)
  // Counts up when something changed, so that everything is loaded again.
  const [revision, setRevision] = useState(0)
  const [error, setError] = useState<unknown>(null)

  const accounts = useRequest(
    useCallback((signal: AbortSignal) => listAccounts(signal), []),
  )
  // The search comes first, so that the list already holds what it linked.
  const load = useCallback(
    async (signal: AbortSignal) => {
      void revision
      const detection = await detectTransfers(signal)
      const linked = await listTransfers(page, signal)
      return { detection, linked }
    },
    [page, revision],
  )
  const result = useRequest(load)
  const known = accounts.value ?? []

  async function act(action: () => Promise<unknown>) {
    setError(null)
    try {
      await action()
      setRevision((r) => r + 1)
    } catch (failure) {
      setError(failure)
    }
  }

  const found = result.value
  const pages = found
    ? Math.max(1, Math.ceil(found.linked.total / TRANSFER_PAGE_SIZE))
    : 1

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('transfers.heading')}
      </Typography>
      <Typography>{t('transfers.description')}</Typography>
      {result.error ? (
        <ErrorAlert subject={t('transfers.failed')} error={result.error} />
      ) : null}
      {error ? (
        <ErrorAlert subject={t('transfers.action.failed')} error={error} />
      ) : null}
      {result.loading && !found && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('transfers.loading')}</Typography>
        </Stack>
      )}
      {found && (
        <>
          {found.detection.linked > 0 && (
            <Alert severity="success">
              {t('transfers.linked', { count: found.detection.linked })}
            </Alert>
          )}
          <Stack spacing={1}>
            <Typography variant="h5" component="h2">
              {t('transfers.suggestions')}
            </Typography>
            {found.detection.suggestions.length === 0 ? (
              <Typography>{t('transfers.suggestions.none')}</Typography>
            ) : (
              <TableContainer>
                <Table
                  size="small"
                  aria-label={t('transfers.suggestions.table')}
                >
                  <TableHead>
                    <TableRow>
                      <TableCell>{t('transfers.out')}</TableCell>
                      <TableCell>{t('transfers.in')}</TableCell>
                      <TableCell>{t('transfers.reason')}</TableCell>
                      <TableCell />
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {found.detection.suggestions.map((suggestion) => {
                      const from = label(suggestion.outgoing, known)
                      const to = label(suggestion.incoming, known)
                      const ids = [
                        suggestion.outgoing.id,
                        suggestion.incoming.id,
                      ]
                      return (
                        <TableRow key={ids.join('-')}>
                          <TableCell>
                            <Side item={suggestion.outgoing} accounts={known} />
                          </TableCell>
                          <TableCell>
                            <Side item={suggestion.incoming} accounts={known} />
                          </TableCell>
                          <TableCell>
                            {t(`transfers.certainty.${suggestion.certainty}`)}
                          </TableCell>
                          <TableCell>
                            <Stack direction="row" spacing={1}>
                              <Button
                                variant="contained"
                                size="small"
                                aria-label={t('transfers.link.label', {
                                  from,
                                  to,
                                })}
                                onClick={() =>
                                  void act(() => linkTransfer(ids))
                                }
                              >
                                {t('transfers.link')}
                              </Button>
                              <Button
                                size="small"
                                aria-label={t('transfers.reject.label', {
                                  from,
                                  to,
                                })}
                                onClick={() => void act(() => rejectPair(ids))}
                              >
                                {t('transfers.reject')}
                              </Button>
                            </Stack>
                          </TableCell>
                        </TableRow>
                      )
                    })}
                  </TableBody>
                </Table>
              </TableContainer>
            )}
            <Button
              onClick={() => setRevision((r) => r + 1)}
              sx={{ alignSelf: 'flex-start' }}
            >
              {t('transfers.search')}
            </Button>
          </Stack>
          <Stack spacing={1}>
            <Typography variant="h5" component="h2">
              {t('transfers.existing')}
            </Typography>
            {found.linked.items.length === 0 ? (
              <Typography>{t('transfers.existing.none')}</Typography>
            ) : (
              <>
                <Typography role="status">
                  {t('transfers.existing.total', {
                    count: found.linked.total,
                  })}
                </Typography>
                <TableContainer>
                  <Table
                    size="small"
                    aria-label={t('transfers.existing.table')}
                  >
                    <TableHead>
                      <TableRow>
                        <TableCell>{t('transfers.out')}</TableCell>
                        <TableCell>{t('transfers.in')}</TableCell>
                        <TableCell>{t('transfers.source')}</TableCell>
                        <TableCell />
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {found.linked.items.map((transfer) => {
                        const { transactions } = transfer
                        const outgoing = transactions.find(
                          (i) => i.amount_minor < 0,
                        )
                        const incoming = transactions.find(
                          (i) => i.amount_minor > 0,
                        )
                        const first = outgoing ?? incoming
                        const description = t(
                          transactions.length === 2
                            ? 'transfers.unlink.label'
                            : 'transfers.unlink.single.label',
                          {
                            from: first ? label(first, known) : '',
                            to: incoming ? label(incoming, known) : '',
                          },
                        )
                        return (
                          <TableRow key={transfer.id}>
                            <TableCell>
                              {outgoing && (
                                <Side item={outgoing} accounts={known} />
                              )}
                            </TableCell>
                            <TableCell>
                              {incoming && (
                                <Side item={incoming} accounts={known} />
                              )}
                            </TableCell>
                            <TableCell>
                              {t(`transfers.source.${transfer.source}`)}
                            </TableCell>
                            <TableCell>
                              <Button
                                size="small"
                                aria-label={description}
                                onClick={() =>
                                  void act(() => unlinkTransfer(transfer.id))
                                }
                              >
                                {t('transfers.unlink')}
                              </Button>
                            </TableCell>
                          </TableRow>
                        )
                      })}
                    </TableBody>
                  </Table>
                </TableContainer>
              </>
            )}
            <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
              <Button disabled={page <= 1} onClick={() => setPage(page - 1)}>
                {t('transfers.page.previous')}
              </Button>
              <Typography>{t('tx.page', { page, pages })}</Typography>
              <Button
                disabled={page >= pages}
                onClick={() => setPage(page + 1)}
              >
                {t('transfers.page.next')}
              </Button>
            </Stack>
          </Stack>
        </>
      )}
    </Stack>
  )
}
