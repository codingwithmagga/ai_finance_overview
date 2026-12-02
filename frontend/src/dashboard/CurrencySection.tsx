import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useTheme } from '@mui/material/styles'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'

import type { Category } from '../api/categories'
import type { CurrencyFigures, DashboardMonth } from '../api/dashboard'
import { categoryPath } from '../categories/conditions'
import {
  formatDate,
  formatMoney,
  formatMonth,
  formatMonthCompact,
} from '../format'
import { t } from '../i18n'
import type { FilterForm } from '../transactions/criteria'
import { BarChart, LineChart } from './charts'
import { figureForm, monthForm } from './links'
import MoneyLink from './MoneyLink'

interface Props {
  figures: CurrencyFigures
  months: DashboardMonth[]
  categories: Category[]
  accountId: string
  onShow: (form: FilterForm) => void
}

function dayNumber(isoDay: string): number {
  return Date.parse(`${isoDay}T00:00:00Z`)
}

export default function CurrencySection({
  figures,
  months,
  categories,
  accountId,
  onShow,
}: Props) {
  const theme = useTheme()
  const { currency, currency_exponent: exponent } = figures
  const money = (minor: number) => formatMoney(minor, currency, exponent)
  const names = months.map((month) => formatMonth(month.first_day))
  const window = {
    from: months[0]?.first_day ?? '',
    to: months[months.length - 1]?.last_day ?? '',
  }
  const uncategorized = figures.categories.find((c) => c.category_id === null)

  function categoryName(id: number | null): string {
    return id === null ? t('dash.category.none') : categoryPath(categories, id)
  }

  return (
    <Stack spacing={3} component="section" aria-labelledby={`dash-${currency}`}>
      <Typography variant="h5" component="h2" id={`dash-${currency}`}>
        {t('dash.currency', { currency })}
      </Typography>
      {uncategorized && uncategorized.total_minor !== 0 && (
        <Alert
          severity="info"
          action={
            <Button
              color="inherit"
              size="small"
              onClick={() =>
                onShow(
                  figureForm(accountId, currency, window.from, window.to, {
                    categoryId: 'none',
                  }),
                )
              }
            >
              {t('dash.uncategorized.show')}
            </Button>
          }
        >
          {t('dash.uncategorized.alert', {
            amount: money(uncategorized.total_minor),
            count: uncategorized.booked_count,
          })}
        </Alert>
      )}

      <Typography variant="h6" component="h3">
        {t('dash.months.heading')}
      </Typography>
      <BarChart
        label={t('dash.chart.bars')}
        categories={months.map((month) => formatMonthCompact(month.first_day))}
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

      <Typography variant="h6" component="h3">
        {t('dash.trend.heading')}
      </Typography>
      <LineChart
        label={t('dash.trend.chart')}
        formatX={(x) => formatDate(new Date(x).toISOString().slice(0, 10))}
        formatY={(y) => money(Math.round(y))}
        series={[
          {
            name: t('dash.trend.series'),
            color: theme.palette.primary.main,
            points: figures.months.map((m, index) => ({
              x: dayNumber(months[index]?.first_day ?? ''),
              y: m.net_minor,
            })),
          },
        ]}
      />

      <Typography variant="h6" component="h3">
        {t('dash.categories.heading')}
      </Typography>
      <Typography variant="body2">
        {t('dash.categories.description')}
      </Typography>
      <TableContainer>
        <Table size="small" aria-label={t('dash.categories.table')}>
          <TableHead>
            <TableRow>
              <TableCell>{t('dash.col.category')}</TableCell>
              {months.map((month, index) => (
                <TableCell key={month.month} align="right">
                  {names[index]}
                  {!month.complete && ' ⚠'}
                </TableCell>
              ))}
              <TableCell align="right">{t('dash.col.total')}</TableCell>
              <TableCell align="right">{t('dash.col.change')}</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {figures.categories.map((row) => {
              const name = categoryName(row.category_id)
              const filter: Partial<FilterForm> = {
                categoryId:
                  row.category_id === null ? 'none' : String(row.category_id),
              }
              return (
                <TableRow key={row.category_id ?? 'none'}>
                  <TableCell component="th" scope="row">
                    {name}
                  </TableCell>
                  {months.map((month, index) => {
                    const amount = row.amounts_minor[index] ?? 0
                    const label = names[index] ?? ''
                    return (
                      <TableCell key={month.month} align="right">
                        {amount === 0 ? (
                          '–'
                        ) : (
                          <MoneyLink
                            amountMinor={amount}
                            currency={currency}
                            exponent={exponent}
                            what={t('dash.show.category', {
                              category: name,
                              month: label,
                            })}
                            onClick={() =>
                              onShow(
                                monthForm(accountId, currency, month, filter),
                              )
                            }
                          />
                        )}
                      </TableCell>
                    )
                  })}
                  <TableCell align="right">
                    <MoneyLink
                      amountMinor={row.total_minor}
                      currency={currency}
                      exponent={exponent}
                      what={t('dash.show.category.total', { category: name })}
                      onClick={() =>
                        onShow(
                          figureForm(
                            accountId,
                            currency,
                            window.from,
                            window.to,
                            filter,
                          ),
                        )
                      }
                    />
                  </TableCell>
                  <TableCell align="right">
                    {row.change_minor === null ? '–' : money(row.change_minor)}
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </TableContainer>
    </Stack>
  )
}
