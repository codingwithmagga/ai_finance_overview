import CircularProgress from '@mui/material/CircularProgress'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import { useTheme } from '@mui/material/styles'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useCallback } from 'react'

import type { Account } from '../api/accounts'
import {
  loadNetWorth,
  type AccountValue,
  type CurrencyTotal,
} from '../api/netWorth'
import CollapsibleSection from '../CollapsibleSection'
import { formatDate, formatSum } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import { LineChart } from './charts'

interface Props {
  accounts: Account[]
}

function dayNumber(isoDay: string): number {
  return Date.parse(`${isoDay}T00:00:00Z`)
}

/** Where a value comes from, so that a cost never passes for a market value. */
function basisText(value: AccountValue): string {
  if (value.basis === 'stated') return t('dash.worth.basis.stated')
  if (value.basis === 'computed') {
    return value.incomplete
      ? `${t('dash.worth.basis.computed')} ⚠ ${t('dash.worth.basis.computed.incomplete')}`
      : t('dash.worth.basis.computed')
  }
  if (value.basis === 'market') return t('dash.worth.basis.market')
  return value.incomplete
    ? `${t('dash.worth.basis.cost')} ⚠ ${t('dash.worth.basis.cost.incomplete')}`
    : t('dash.worth.basis.cost')
}

/**
 * The total of all accounts per currency, whatever the account filter of the
 * page says; its history opens on request.
 */
export default function NetWorthSection({ accounts }: Props) {
  const found = useRequest(
    useCallback((signal: AbortSignal) => loadNetWorth(signal), []),
  )
  const worth = found.value
  const accountOf = (id: number) => accounts.find((a) => a.id === id)
  const accountName = (id: number) => accountOf(id)?.name ?? ''
  const holdsSecurities = (id: number) => accountOf(id)?.type === 'securities'
  /** A securities account has its holdings and its cash in rows of their own. */
  const rowName = (value: AccountValue) => {
    const account = accountName(value.account_id)
    if (!holdsSecurities(value.account_id)) return account
    return value.basis === 'market' || value.basis === 'cost'
      ? t('dash.worth.part.holdings', { account })
      : t('dash.worth.part.cash', { account })
  }
  const hasComputedCash = worth?.accounts.some(
    (v) => v.basis === 'computed' && holdsSecurities(v.account_id),
  )

  return (
    <Stack spacing={2} component="section" aria-labelledby="dash-worth">
      <Typography variant="h5" component="h2" id="dash-worth">
        {t('dash.worth.heading')}
      </Typography>
      {found.error ? (
        <ErrorAlert subject={t('dash.worth.failed')} error={found.error} />
      ) : null}
      {found.loading && !worth && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('dash.worth.loading')}</Typography>
        </Stack>
      )}
      {worth && worth.totals.length === 0 && (
        <Typography>{t('dash.worth.none')}</Typography>
      )}
      {worth && worth.totals.length > 0 && (
        <>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
            {worth.totals.map((total) => (
              <Paper key={total.currency} variant="outlined" sx={{ p: 2 }}>
                <Typography variant="body2" color="text.secondary">
                  {t('dash.worth.total', { currency: total.currency })}
                </Typography>
                <Typography
                  variant="h4"
                  component="p"
                  sx={{ fontVariantNumeric: 'tabular-nums' }}
                >
                  {formatSum(
                    total.total_minor,
                    total.currency,
                    total.currency_exponent,
                  )}
                </Typography>
              </Paper>
            ))}
          </Stack>
          <TableContainer>
            <Table size="small" aria-label={t('dash.worth.table')}>
              <TableHead>
                <TableRow>
                  <TableCell>{t('dash.col.account')}</TableCell>
                  <TableCell>{t('dash.worth.col.basis')}</TableCell>
                  <TableCell>{t('dash.worth.col.asOf')}</TableCell>
                  <TableCell align="right">
                    {t('dash.worth.col.value')}
                  </TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {worth.accounts.map((value) => (
                  <TableRow
                    key={`${value.account_id}-${value.currency}-${value.basis}`}
                  >
                    <TableCell component="th" scope="row">
                      {rowName(value)}
                    </TableCell>
                    <TableCell>{basisText(value)}</TableCell>
                    <TableCell>{formatDate(value.as_of)}</TableCell>
                    <TableCell
                      align="right"
                      sx={{ fontVariantNumeric: 'tabular-nums' }}
                    >
                      {formatSum(
                        value.value_minor,
                        value.currency,
                        value.currency_exponent,
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </>
      )}
      {hasComputedCash && (
        <Typography variant="body2">{t('dash.worth.cash.note')}</Typography>
      )}
      {worth && worth.missing_account_ids.length > 0 && (
        <Typography variant="body2">
          {t('dash.worth.missing', {
            accounts: worth.missing_account_ids.map(accountName).join(', '),
          })}
        </Typography>
      )}
      {worth && worth.totals.length > 0 && (
        <CollapsibleSection
          area="dashboard"
          storageKey="net-worth-history"
          title={t('dash.worth.history.heading')}
          level="h3"
          initiallyCollapsed
        >
          <Typography variant="body2">
            {t('dash.worth.history.description')}
          </Typography>
          {worth.totals.map((total) => (
            <History key={total.currency} total={total} />
          ))}
        </CollapsibleSection>
      )}
    </Stack>
  )
}

function History({ total }: { total: CurrencyTotal }) {
  const theme = useTheme()
  const { currency, currency_exponent: exponent } = total
  const money = (minor: number) => formatSum(minor, currency, exponent)
  return (
    <Stack spacing={1}>
      <LineChart
        label={t('dash.worth.history.chart', { currency })}
        formatX={(x) => formatDate(new Date(x).toISOString().slice(0, 10))}
        formatY={(y) => money(Math.round(y))}
        series={[
          {
            name: t('dash.worth.total', { currency }),
            color: theme.palette.primary.main,
            points: total.points.map((p) => ({
              x: dayNumber(p.date),
              y: p.total_minor,
            })),
          },
        ]}
      />
      <TableContainer sx={{ maxHeight: 320 }}>
        <Table
          size="small"
          stickyHeader
          aria-label={t('dash.worth.history.table', { currency })}
        >
          <TableHead>
            <TableRow>
              <TableCell>{t('dash.col.date')}</TableCell>
              <TableCell align="right">{t('dash.worth.col.total')}</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {[...total.points].reverse().map((point) => (
              <TableRow key={point.date}>
                <TableCell>{formatDate(point.date)}</TableCell>
                <TableCell
                  align="right"
                  sx={{ fontVariantNumeric: 'tabular-nums' }}
                >
                  {money(point.total_minor)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Stack>
  )
}
