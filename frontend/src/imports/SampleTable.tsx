import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'

import type { Inspection } from '../api/csv'
import { t } from '../i18n'

interface Props {
  rows: Inspection['rows']
  /** The number of the line with the column names, if chosen. */
  headerLine: string
}

/** The start of a CSV file, with the numbers that error messages name. */
export default function SampleTable({ rows, headerLine }: Props) {
  const width = Math.max(0, ...rows.map((row) => row.fields.length))
  const columns = Array.from({ length: width }, (_, index) => index)
  return (
    // Focusable, so that the keyboard can scroll it.
    <TableContainer sx={{ maxHeight: 260 }} tabIndex={0}>
      <Table size="small" stickyHeader aria-label={t('mapping.sample')}>
        <TableHead>
          <TableRow>
            <TableCell>{t('mapping.sample.line')}</TableCell>
            {columns.map((column) => (
              <TableCell key={column}>
                {t('location.column', { value: column + 1 })}
              </TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.line} selected={String(row.line) === headerLine}>
              <TableCell>{row.line}</TableCell>
              {columns.map((column) => (
                <TableCell key={column} sx={{ whiteSpace: 'nowrap' }}>
                  {row.fields[column]}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}
