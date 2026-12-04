import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'

import type { SearchResult } from '../api/transactions'
import { formatMoney } from '../format'
import { t } from '../i18n'

/** The backend adds up; every currency has its own row. */
export default function Totals({ result }: { result: SearchResult }) {
  return (
    <Stack spacing={1}>
      <Typography variant="h6" component="h2">
        {t('tx.totals.heading')}
      </Typography>
      {result.totals.length === 0 ? (
        <Typography>{t('tx.totals.none')}</Typography>
      ) : (
        <Table size="small" aria-label={t('tx.totals.heading')}>
          <TableHead>
            <TableRow>
              <TableCell>{t('tx.totals.currency')}</TableCell>
              <TableCell align="right">{t('tx.totals.income')}</TableCell>
              <TableCell align="right">{t('tx.totals.expense')}</TableCell>
              <TableCell align="right">{t('tx.totals.count')}</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {result.totals.map((row) => (
              <TableRow key={row.currency}>
                <TableCell>{row.currency}</TableCell>
                <TableCell align="right">
                  {formatMoney(
                    row.income_minor,
                    row.currency,
                    row.currency_exponent,
                  )}
                </TableCell>
                <TableCell align="right">
                  {formatMoney(
                    row.expense_minor,
                    row.currency,
                    row.currency_exponent,
                  )}
                </TableCell>
                <TableCell align="right">{row.booked_count}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      {result.transfer_count > 0 && (
        <Typography variant="body2">
          {t('tx.totals.transfers', { count: result.transfer_count })}
        </Typography>
      )}
      {result.asset_movement_count > 0 && (
        <Typography variant="body2">
          {t('tx.totals.movements', { count: result.asset_movement_count })}
        </Typography>
      )}
      {result.pending_count > 0 && (
        <Typography variant="body2">
          {t('tx.totals.pending', { count: result.pending_count })}
        </Typography>
      )}
    </Stack>
  )
}
