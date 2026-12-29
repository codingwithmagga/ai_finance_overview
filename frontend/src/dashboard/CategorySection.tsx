import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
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
import { formatMoney, formatMonth } from '../format'
import { t } from '../i18n'
import type { FilterForm } from '../transactions/criteria'
import { figureForm, monthForm } from './links'
import MoneyLink from './MoneyLink'
import { lacksData } from './monthNote'

interface Props {
  figures: CurrencyFigures
  months: DashboardMonth[]
  categories: Category[]
  accountId: string
  /** Names the currency; needed only when there is more than one. */
  showCurrency: boolean
  onShow: (form: FilterForm) => void
}

/** The amounts per top-level category and month in one currency. */
export default function CategorySection({
  figures,
  months,
  categories,
  accountId,
  showCurrency,
  onShow,
}: Props) {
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
    <Stack
      spacing={2}
      component="section"
      aria-label={t('dash.currency', { currency })}
    >
      {showCurrency && (
        <Typography variant="h5" component="h2">
          {t('dash.currency', { currency })}
        </Typography>
      )}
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

      <TableContainer>
        <Table size="small" aria-label={t('dash.categories.table')}>
          <TableHead>
            <TableRow>
              <TableCell>{t('dash.col.category')}</TableCell>
              {months.map((month, index) => (
                <TableCell key={month.month} align="right">
                  {names[index]}
                  {lacksData(month) && ' ⚠'}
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
