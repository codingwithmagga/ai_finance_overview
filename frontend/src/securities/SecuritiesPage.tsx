import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'

import { listAccounts, type Account } from '../api/accounts'
import { listHoldings, type Holding } from '../api/securities'
import {
  formatDate,
  formatMoney,
  formatQuantity,
  formatSum,
} from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

function load(signal: AbortSignal) {
  return Promise.all([listAccounts(signal), listHoldings(signal)])
}

/** Quantity and invested money per security. The backend does the arithmetic. */
export default function SecuritiesPage() {
  const result = useRequest(load)
  const [accounts, holdings] = result.value ?? [undefined, undefined]

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('securities.heading')}
      </Typography>
      <Typography>{t('securities.description')}</Typography>
      <Typography variant="body2">{t('securities.realized.hint')}</Typography>
      {result.error ? (
        <ErrorAlert subject={t('securities.failed')} error={result.error} />
      ) : null}
      {result.loading && !holdings && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('securities.loading')}</Typography>
        </Stack>
      )}
      {accounts && holdings && holdings.length === 0 && (
        <Typography>{t('securities.none')}</Typography>
      )}
      {accounts &&
        holdings &&
        accountsWithHoldings(accounts, holdings).map(([account, rows]) => (
          <HoldingTable key={account.id} account={account} rows={rows} />
        ))}
    </Stack>
  )
}

function accountsWithHoldings(
  accounts: Account[],
  holdings: Holding[],
): [Account, Holding[]][] {
  return accounts.flatMap((account) => {
    const rows = holdings.filter((h) => h.account_id === account.id)
    return rows.length > 0 ? [[account, rows] as [Account, Holding[]]] : []
  })
}

function HoldingTable({
  account,
  rows,
}: {
  account: Account
  rows: Holding[]
}) {
  const label = t('securities.table', { account: account.name })
  return (
    <Stack spacing={1} component="section" aria-label={account.name}>
      <Typography variant="h5" component="h2">
        {account.name}
      </Typography>
      <TableContainer>
        <Table size="small" aria-label={label}>
          <TableHead>
            <TableRow>
              <TableCell>{t('securities.column.security')}</TableCell>
              <TableCell align="right">{t('securities.column.quantity')}</TableCell>
              <TableCell align="right">{t('securities.column.invested')}</TableCell>
              <TableCell align="right">{t('securities.column.bought')}</TableCell>
              <TableCell align="right">{t('securities.column.sold')}</TableCell>
              <TableCell align="right">
                {t('securities.column.realized')}
              </TableCell>
              <TableCell>{t('securities.column.last')}</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={`${row.symbol}-${row.currency}`}>
                <TableCell sx={{ overflowWrap: 'anywhere' }}>
                  {row.name ?? row.symbol}
                  <Typography variant="caption" sx={{ display: 'block' }}>
                    {row.symbol}
                  </Typography>
                </TableCell>
                <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                  {formatQuantity(row.quantity)}
                  {row.incomplete && (
                    <Typography variant="caption" sx={{ display: 'block' }}>
                      <span aria-hidden>⚠ </span>
                      {t('securities.incomplete')}
                    </Typography>
                  )}
                  {!row.incomplete && Number(row.quantity) === 0 && (
                    <Typography variant="caption" sx={{ display: 'block' }}>
                      {t('securities.closed')}
                    </Typography>
                  )}
                </TableCell>
                <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                  {money(row.invested_minor, row)}
                </TableCell>
                <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                  {money(row.bought_minor, row)}
                </TableCell>
                <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                  {money(row.sold_minor, row)}
                </TableCell>
                <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                  {formatMoney(
                    row.realized_minor,
                    row.currency,
                    row.currency_exponent,
                  )}
                </TableCell>
                <TableCell>{formatDate(row.last_booking_date)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Stack>
  )
}

function money(minor: number, row: Holding): string {
  return formatSum(minor, row.currency, row.currency_exponent)
}
