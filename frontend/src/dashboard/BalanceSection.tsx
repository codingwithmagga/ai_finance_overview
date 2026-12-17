import Stack from '@mui/material/Stack'
import { useTheme } from '@mui/material/styles'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'

import type { Account } from '../api/accounts'
import type { BalanceSeries } from '../api/dashboard'
import { formatDate, formatMoney } from '../format'
import { t } from '../i18n'
import type { FilterForm } from '../transactions/criteria'
import { figureForm } from './links'
import MoneyLink from './MoneyLink'
import { LineChart } from './charts'

interface Props {
  series: BalanceSeries[]
  accounts: Account[]
  onShow: (form: FilterForm) => void
}

function dayNumber(isoDay: string): number {
  return Date.parse(`${isoDay}T00:00:00Z`)
}

/**
 * Balances that files stated, and computed ones of building savings accounts,
 * per currency and account; never added up.
 */
export default function BalanceSection({ series, accounts, onShow }: Props) {
  const theme = useTheme()
  const colors = [
    theme.palette.primary.main,
    theme.palette.secondary.main,
    theme.palette.warning.main,
  ]
  const currencies = [...new Set(series.map((s) => s.currency))]
  const accountName = (id: number) =>
    accounts.find((a) => a.id === id)?.name ?? ''
  // A computed balance must not pass for one that a bank stated.
  const name = (one: BalanceSeries) =>
    one.computed
      ? t('dash.balances.computed', { account: accountName(one.account_id) })
      : accountName(one.account_id)

  return (
    <Stack spacing={2} component="section" aria-labelledby="dash-balances">
      <Typography variant="h5" component="h2" id="dash-balances">
        {t('dash.balances.heading')}
      </Typography>
      <Typography variant="body2">{t('dash.balances.description')}</Typography>
      {series.length === 0 && (
        <Typography>{t('dash.balances.none')}</Typography>
      )}
      {currencies.map((currency) => {
        const own = series.filter((s) => s.currency === currency)
        const exponent = own[0]?.currency_exponent ?? 2
        const money = (minor: number) => formatMoney(minor, currency, exponent)
        return (
          <Stack key={currency} spacing={2}>
            <LineChart
              label={t('dash.balances.chart', { currency })}
              formatX={(x) =>
                formatDate(new Date(x).toISOString().slice(0, 10))
              }
              formatY={(y) => money(Math.round(y))}
              series={own.map((one, index) => ({
                name: name(one),
                color:
                  colors[index % colors.length] ?? theme.palette.primary.main,
                points: one.points.map((p) => ({
                  x: dayNumber(p.date),
                  y: p.balance_minor,
                })),
              }))}
            />
            <Table
              size="small"
              aria-label={t('dash.balances.table', { currency })}
            >
              <TableHead>
                <TableRow>
                  <TableCell>{t('dash.col.account')}</TableCell>
                  <TableCell>{t('dash.col.date')}</TableCell>
                  <TableCell align="right">{t('dash.col.balance')}</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {own.flatMap((one) =>
                  one.points.map((point) => (
                    <TableRow key={`${one.account_id}-${String(one.computed)}-${point.date}`}>
                      <TableCell>{name(one)}</TableCell>
                      <TableCell>{formatDate(point.date)}</TableCell>
                      <TableCell align="right">
                        <MoneyLink
                          amountMinor={point.balance_minor}
                          currency={currency}
                          exponent={exponent}
                          what={`${name(one)} ${formatDate(point.date)}`}
                          onClick={() =>
                            onShow(
                              figureForm(
                                String(one.account_id),
                                currency,
                                '',
                                point.date,
                                { status: '', transfer: '' },
                              ),
                            )
                          }
                        />
                      </TableCell>
                    </TableRow>
                  )),
                )}
              </TableBody>
            </Table>
          </Stack>
        )
      })}
    </Stack>
  )
}
