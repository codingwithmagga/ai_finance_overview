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
import {
  getPriceSettings,
  listHoldings,
  type Holding,
} from '../api/securities'
import {
  formatDate,
  formatMoney,
  formatPrice,
  formatQuantity,
  formatSum,
} from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import IsinDialog from './IsinDialog'
import PriceStatus from './PriceStatus'

/** The price service's code for cryptocurrencies, which have no exchange. */
const CRYPTO_EXCHANGE = 'CC'

function load(signal: AbortSignal) {
  return Promise.all([
    listAccounts(signal),
    listHoldings(signal),
    getPriceSettings(signal),
  ])
}

/** Quantity, invested money, and value per security. The backend does the arithmetic. */
export default function SecuritiesPage() {
  const [revision, setRevision] = useState(0)
  const result = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return load(signal)
      },
      [revision],
    ),
  )
  const [accounts, holdings, prices] = result.value ?? []
  const reload = () => setRevision((r) => r + 1)

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('securities.heading')}
      </Typography>
      <Typography>{t('securities.description')}</Typography>
      <Typography variant="body2">{t('securities.realized.hint')}</Typography>
      {prices && (
        <PriceStatus
          settings={prices}
          onFetched={reload}
        />
      )}
      {result.error ? (
        <ErrorAlert subject={t('securities.failed')} error={result.error} />
      ) : null}
      {result.loading && !holdings && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('securities.loading')}</Typography>
        </Stack>
      )}
      {holdings?.some((holding) => holding.cost_missing) && (
        <Alert severity="info">{t('securities.costMissing.hint')}</Alert>
      )}
      {prices?.enabled && holdings?.some(lacksIsin) && (
        <Alert severity="info">{t('securities.isinMissing.hint')}</Alert>
      )}
      {accounts && holdings && holdings.length === 0 && (
        <Typography>{t('securities.none')}</Typography>
      )}
      {accounts &&
        holdings &&
        accountsWithHoldings(accounts, holdings).map(([account, rows]) => (
          <HoldingTable
            key={account.id}
            account={account}
            rows={rows}
            onChanged={reload}
          />
        ))}
    </Stack>
  )
}

/** What is no longer held needs no price. */
function isHeld(holding: Holding): boolean {
  return Number(holding.quantity) > 0
}

function lacksIsin(holding: Holding): boolean {
  return holding.takes_isin && holding.isin === null && isHeld(holding)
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
  onChanged,
}: {
  account: Account
  rows: Holding[]
  onChanged: () => void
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
              <TableCell align="right">{t('securities.column.price')}</TableCell>
              <TableCell align="right">{t('securities.column.value')}</TableCell>
              <TableCell align="right">{t('securities.column.gain')}</TableCell>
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
                  <IsinEntry row={row} onChanged={onChanged} />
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
                <PriceCells row={row} />
                <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                  {money(row.invested_minor, row)}
                  {row.cost_missing && (
                    <Typography variant="caption" sx={{ display: 'block' }}>
                      <span aria-hidden>⚠ </span>
                      {t('securities.costMissing')}
                    </Typography>
                  )}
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

/** The ISIN of a held security that was imported with its WKN. */
function IsinEntry({
  row,
  onChanged,
}: {
  row: Holding
  onChanged: () => void
}) {
  const [editing, setEditing] = useState(false)
  if (!row.takes_isin || !isHeld(row)) return null
  const name = row.name ?? row.symbol
  const action = row.isin ? 'isin.change' : 'isin.enter'
  return (
    <>
      <Typography variant="caption" sx={{ display: 'block' }}>
        {row.isin ? (
          t('securities.isin', { isin: row.isin })
        ) : (
          <>
            <span aria-hidden>⚠ </span>
            {t('securities.isinMissing')}
          </>
        )}
      </Typography>
      <Button
        size="small"
        aria-label={t(`${action}.label`, { name })}
        onClick={() => setEditing(true)}
      >
        {t(action)}
      </Button>
      {editing && (
        <IsinDialog
          holding={row}
          onSaved={onChanged}
          onClose={() => setEditing(false)}
        />
      )}
    </>
  )
}

/** Price with its day, value, and gain. What is unknown says so in words. */
function PriceCells({ row }: { row: Holding }) {
  const unknown = t('securities.price.none')
  return (
    <>
      <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
        {row.price === null ? unknown : formatPrice(row.price, row.currency)}
        {row.price_date && (
          <Typography variant="caption" sx={{ display: 'block' }}>
            {t('securities.price.asOf', {
              date: formatDate(row.price_date),
              exchange:
                row.price_exchange === CRYPTO_EXCHANGE
                  ? t('securities.price.crypto')
                  : (row.price_exchange ?? ''),
            })}
          </Typography>
        )}
        {row.price_converted_from && (
          <Typography variant="caption" sx={{ display: 'block' }}>
            {t('securities.price.converted', {
              currency: row.price_converted_from,
            })}
          </Typography>
        )}
      </TableCell>
      <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
        {row.market_value_minor === null
          ? '–'
          : money(row.market_value_minor, row)}
      </TableCell>
      <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
        {row.gain_minor === null
          ? '–'
          : formatMoney(row.gain_minor, row.currency, row.currency_exponent)}
      </TableCell>
    </>
  )
}

function money(minor: number, row: Holding): string {
  return formatSum(minor, row.currency, row.currency_exponent)
}
