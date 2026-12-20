import Stack from '@mui/material/Stack'
import { useTheme } from '@mui/material/styles'
import Button from '@mui/material/Button'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'

import type { CurrencyFigures, DashboardMonth } from '../api/dashboard'
import CollapsibleSection from '../CollapsibleSection'
import { formatMoney, formatMonth, formatMonthCompact } from '../format'
import { t } from '../i18n'
import type { FilterForm } from '../transactions/criteria'
import { BarChart } from './charts'
import { monthForm } from './links'
import MoneyLink from './MoneyLink'

interface Props {
  figures: CurrencyFigures
  months: DashboardMonth[]
  accountId: string
  /** Names the currency; needed only when there is more than one. */
  showCurrency: boolean
  onShow: (form: FilterForm) => void
}

/** Income and expense per month in one currency, as a chart and a table. */
export default function MonthSection({
  figures,
  months,
  accountId,
  showCurrency,
  onShow,
}: Props) {
  const theme = useTheme()
  const { currency, currency_exponent: exponent } = figures
  const money = (minor: number) => formatMoney(minor, currency, exponent)
  const names = months.map((month) => formatMonth(month.first_day))

  function details(index: number): string[] {
    const row = figures.months[index]
    const month = months[index]
    if (!row || !month) return []
    return [
      names[index] ?? '',
      `${t('dash.col.income')}: ${money(row.income_minor)}`,
      `${t('dash.col.expense')}: ${money(row.expense_minor)}`,
      `${t('dash.col.net')}: ${money(row.net_minor)}`,
      ...(month.complete ? [] : [`⚠ ${t('dash.incomplete')}`]),
    ]
  }

  return (
    <Stack
      spacing={2}
      component="section"
      aria-label={t('dash.currency', { currency })}
    >
      {showCurrency && (
        <Typography variant="h6" component="h3">
          {t('dash.currency', { currency })}
        </Typography>
      )}
      <BarChart
        label={t('dash.chart.bars')}
        categories={months.map((month) => formatMonthCompact(month.first_day))}
        details={(index) => details(index)}
        maximumLabel={t('dash.chart.largest', {
          amount: money(
            Math.max(
              0,
              ...figures.months.flatMap((m) => [
                m.income_minor,
                -m.expense_minor,
              ]),
            ),
          ),
        })}
        series={[
          {
            name: t('dash.series.income'),
            color: theme.palette.success.main,
            values: figures.months.map((m) => m.income_minor),
          },
          {
            name: t('dash.series.expense'),
            color: theme.palette.error.main,
            striped: true,
            values: figures.months.map((m) => -m.expense_minor),
          },
        ]}
      />
      <CollapsibleSection
        area="dashboard"
        storageKey="months-table"
        title={t('dash.months.table.toggle')}
        level="h4"
        initiallyCollapsed
      >
        <TableContainer>
          <Table size="small" aria-label={t('dash.months.table')}>
            <TableHead>
              <TableRow>
                <TableCell>{t('dash.col.month')}</TableCell>
                <TableCell align="right">{t('dash.col.income')}</TableCell>
                <TableCell align="right">{t('dash.col.expense')}</TableCell>
                <TableCell align="right">{t('dash.col.net')}</TableCell>
                <TableCell align="right">{t('dash.col.count')}</TableCell>
                <TableCell>{t('dash.col.note')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {figures.months.map((row, index) => {
                const month = months[index]
                const name = names[index]
                if (!month || !name) return null
                return (
                  <TableRow key={month.month}>
                    <TableCell component="th" scope="row">
                      {name}
                    </TableCell>
                    <TableCell align="right">
                      <MoneyLink
                        amountMinor={row.income_minor}
                        currency={currency}
                        exponent={exponent}
                        what={t('dash.show.income', { month: name })}
                        onClick={() =>
                          onShow(
                            monthForm(accountId, currency, month, {
                              direction: 'income',
                            }),
                          )
                        }
                      />
                    </TableCell>
                    <TableCell align="right">
                      <MoneyLink
                        amountMinor={row.expense_minor}
                        currency={currency}
                        exponent={exponent}
                        what={t('dash.show.expense', { month: name })}
                        onClick={() =>
                          onShow(
                            monthForm(accountId, currency, month, {
                              direction: 'expense',
                            }),
                          )
                        }
                      />
                    </TableCell>
                    <TableCell align="right">{money(row.net_minor)}</TableCell>
                    <TableCell align="right">
                      <Button
                        size="small"
                        color="inherit"
                        onClick={() =>
                          onShow(monthForm(accountId, currency, month))
                        }
                        aria-label={`${row.booked_count}, ${t('dash.show', { what: t('dash.show.month', { month: name }) })}`}
                        sx={{ minWidth: 0, textDecoration: 'underline' }}
                      >
                        {row.booked_count}
                      </Button>
                    </TableCell>
                    <TableCell>
                      {month.complete
                        ? t('dash.complete')
                        : `⚠ ${t('dash.incomplete')}`}
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </TableContainer>
      </CollapsibleSection>
    </Stack>
  )
}
