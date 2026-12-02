import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'

import Typography from '@mui/material/Typography'

import type { PreviewEntry } from '../api/imports'
import { formatOriginal } from '../format'
import { t } from '../i18n'
import { amountOf, dayOf } from './transactions'

interface Props {
  label: string
  entries: PreviewEntry[]
}

export default function TransactionTable({ label, entries }: Props) {
  return (
    <TableContainer>
      <Table size="small" aria-label={label}>
        <TableHead>
          <TableRow>
            <TableCell>{t('column.date')}</TableCell>
            <TableCell>{t('column.counterparty')}</TableCell>
            <TableCell>{t('column.purpose')}</TableCell>
            <TableCell align="right">{t('column.amount')}</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {entries.map(({ position, transaction }) => (
            <TableRow key={position}>
              <TableCell>{dayOf(transaction)}</TableCell>
              <TableCell sx={{ overflowWrap: 'anywhere' }}>
                {transaction.counterparty_name ??
                  transaction.counterparty_iban ??
                  '–'}
              </TableCell>
              <TableCell
                sx={{ whiteSpace: 'pre-line', overflowWrap: 'anywhere' }}
              >
                {transaction.purpose ?? '–'}
              </TableCell>
              <TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>
                {amountOf(transaction)}
                {formatOriginal(transaction) && (
                  <Typography variant="caption" sx={{ display: 'block' }}>
                    {t('tx.original', {
                      amount: formatOriginal(transaction) ?? '',
                    })}
                  </Typography>
                )}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}
