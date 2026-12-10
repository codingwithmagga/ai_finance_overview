import Button from '@mui/material/Button'
import Card from '@mui/material/Card'
import CardContent from '@mui/material/CardContent'
import Collapse from '@mui/material/Collapse'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogContentText from '@mui/material/DialogContentText'
import DialogTitle from '@mui/material/DialogTitle'
import MenuItem from '@mui/material/MenuItem'
import Stack from '@mui/material/Stack'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useId, useState } from 'react'

import type { Series } from '../api/recurring'
import DocumentLinks from '../documents/DocumentLinks'
import { formatDate, formatMoney } from '../format'
import { t } from '../i18n'
import { seriesName } from './names'

export type Kind = 'suggestion' | 'series' | 'rejected'

interface Props {
  series: Series
  kind: Kind
  /** Other confirmed series in the same currency that this one can absorb. */
  mergeTargets?: Series[]
  onConfirm?: () => void
  onReject?: () => void
  onEnd?: (ended: boolean) => void
  onForget?: () => void
  onMerge?: (otherId: number) => void
  onCreateContract?: () => void
  /** A document was linked to the series or unlinked from it. */
  onDocumentsChanged?: () => void
}

function money(series: Series, minor: number): string {
  return formatMoney(minor, series.currency, series.currency_exponent)
}

/** One series or suggestion, with the payments that led to it. */
export default function SeriesCard({
  series,
  kind,
  mergeTargets = [],
  onConfirm,
  onReject,
  onEnd,
  onForget,
  onMerge,
  onCreateContract,
  onDocumentsChanged,
}: Props) {
  const [open, setOpen] = useState(false)
  const [showDocuments, setShowDocuments] = useState(false)
  const documentsId = useId()
  const [other, setOther] = useState('')
  const [confirmingForget, setConfirmingForget] = useState(false)
  const tableId = useId()
  const name = seriesName(series)
  const interval = t(`recurring.interval.${series.interval}`)
  const contract = series.contract

  function forget() {
    // Forgetting a series silently would cost its contract the payments and
    // remove its document links.
    if (contract || series.document_count > 0) {
      setConfirmingForget(true)
    } else {
      onForget?.()
    }
  }

  return (
    <Card variant="outlined" component="article" aria-label={name}>
      <CardContent>
        <Stack spacing={1}>
          <Stack
            direction="row"
            spacing={2}
            sx={{ flexWrap: 'wrap', alignItems: 'baseline' }}
          >
            <Typography variant="h6" component="h3">
              {name}
            </Typography>
            <Typography>
              {interval}
              {series.ended ? `, ${t('recurring.ended')}` : ''}
            </Typography>
          </Stack>
          {kind === 'suggestion' || kind === 'rejected' ? (
            <Typography variant="body2">
              {t(`recurring.basis.${series.basis}`, {
                count: series.payment_count,
                interval,
                first: formatDate(series.first_day),
                last: formatDate(series.last_day),
              })}
            </Typography>
          ) : null}
          <Stack direction="row" spacing={4} sx={{ flexWrap: 'wrap' }}>
            <Figure label={t('recurring.amount')}>
              {money(series, series.amount_minor)}
            </Figure>
            <Figure label={t('recurring.monthly')}>
              {money(series, series.monthly_minor)}
            </Figure>
            <Figure label={t('recurring.yearly')}>
              {money(series, series.yearly_minor)}
            </Figure>
            {kind === 'series' ? (
              <Figure label={t('recurring.next')}>
                {series.next_expected
                  ? formatDate(series.next_expected)
                  : t('recurring.next.none')}
              </Figure>
            ) : null}
          </Stack>
          {contract ? (
            <Typography variant="body2">
              {t('recurring.contract', { name: contract.name })}
            </Typography>
          ) : null}
          {series.missed > 0 ? (
            <Typography role="status">
              {t('recurring.missed', { count: series.missed })}
            </Typography>
          ) : null}
          {series.price_changes.map((change) => (
            <Typography key={change.day} variant="body2">
              {t('recurring.priceChange', {
                day: formatDate(change.day),
                from: money(series, change.from_minor),
                to: money(series, change.to_minor),
              })}
            </Typography>
          ))}
          <Stack direction="row" spacing={1} sx={{ flexWrap: 'wrap' }}>
            {kind === 'suggestion' ? (
              <>
                <Button
                  variant="contained"
                  size="small"
                  aria-label={t('recurring.confirm.label', { name })}
                  onClick={onConfirm}
                >
                  {t('recurring.confirm')}
                </Button>
                <Button
                  size="small"
                  aria-label={t('recurring.reject.label', { name })}
                  onClick={onReject}
                >
                  {t('recurring.reject')}
                </Button>
              </>
            ) : null}
            {kind === 'series' ? (
              <Button
                size="small"
                aria-label={t(
                  series.ended
                    ? 'recurring.resume.label'
                    : 'recurring.end.label',
                  { name },
                )}
                onClick={() => onEnd?.(!series.ended)}
              >
                {t(series.ended ? 'recurring.resume' : 'recurring.end')}
              </Button>
            ) : null}
            {kind === 'series' && !contract ? (
              <Button
                size="small"
                aria-label={t('recurring.createContract.label', { name })}
                onClick={onCreateContract}
              >
                {t('recurring.createContract')}
              </Button>
            ) : null}
            {kind !== 'suggestion' ? (
              <Button
                size="small"
                aria-label={t('recurring.forget.label', { name })}
                onClick={forget}
              >
                {t('recurring.forget')}
              </Button>
            ) : null}
            {kind === 'series' ? (
              <Button
                size="small"
                aria-expanded={showDocuments}
                aria-controls={showDocuments ? documentsId : undefined}
                aria-label={t('documents.toggle.label', { name })}
                onClick={() => setShowDocuments(!showDocuments)}
              >
                {t('documents.toggle', { count: series.document_count })}
              </Button>
            ) : null}
            <Button
              size="small"
              aria-expanded={open}
              aria-controls={tableId}
              onClick={() => setOpen(!open)}
            >
              {t(open ? 'recurring.payments.hide' : 'recurring.payments')}
            </Button>
          </Stack>
          {kind === 'series' && mergeTargets.length > 0 ? (
            <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
              <TextField
                select
                size="small"
                label={t('recurring.merge.label', { name })}
                value={other}
                onChange={(event) => setOther(event.target.value)}
                sx={{ minWidth: 240 }}
              >
                {mergeTargets.map((target) => (
                  <MenuItem key={target.id} value={String(target.id)}>
                    {seriesName(target)}, {money(target, target.amount_minor)}
                  </MenuItem>
                ))}
              </TextField>
              <Button
                size="small"
                disabled={other === ''}
                aria-label={t('recurring.merge.button.label', { name })}
                onClick={() => {
                  onMerge?.(Number(other))
                  setOther('')
                }}
              >
                {t('recurring.merge')}
              </Button>
            </Stack>
          ) : null}
          {kind === 'series' && showDocuments ? (
            <div id={documentsId}>
              <DocumentLinks
                target={{ series_id: series.id }}
                defaultKind="other"
                onChanged={onDocumentsChanged}
              />
            </div>
          ) : null}
          <Collapse in={open} unmountOnExit>
            <Table
              id={tableId}
              size="small"
              aria-label={t('recurring.payments.label', { name })}
            >
              <TableHead>
                <TableRow>
                  <TableCell>{t('recurring.payments.date')}</TableCell>
                  <TableCell align="right">
                    {t('recurring.payments.amount')}
                  </TableCell>
                  <TableCell>{t('recurring.payments.purpose')}</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {series.transactions.map((transaction) => (
                  <TableRow key={transaction.id}>
                    <TableCell>
                      {transaction.booking_date
                        ? formatDate(transaction.booking_date)
                        : ''}
                    </TableCell>
                    <TableCell align="right">
                      {formatMoney(
                        transaction.amount_minor,
                        transaction.currency,
                        transaction.currency_exponent,
                      )}
                    </TableCell>
                    <TableCell sx={{ overflowWrap: 'anywhere' }}>
                      {transaction.purpose}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Collapse>
        </Stack>
      </CardContent>
      {confirmingForget ? (
        <Dialog open onClose={() => setConfirmingForget(false)}>
          <DialogTitle>{t('recurring.forget.title')}</DialogTitle>
          <DialogContent>
            {contract ? (
              <DialogContentText>
                {t('recurring.forget.text', { name, contract: contract.name })}
              </DialogContentText>
            ) : null}
            {series.document_count > 0 ? (
              <DialogContentText>
                {t('recurring.forget.documents', {
                  name,
                  count: series.document_count,
                })}
              </DialogContentText>
            ) : null}
          </DialogContent>
          <DialogActions>
            <Button onClick={() => setConfirmingForget(false)}>
              {t('dialog.cancel')}
            </Button>
            <Button
              color="error"
              onClick={() => {
                setConfirmingForget(false)
                onForget?.()
              }}
            >
              {t(
                contract
                  ? 'recurring.forget.confirm'
                  : 'recurring.forget.documents.confirm',
              )}
            </Button>
          </DialogActions>
        </Dialog>
      ) : null}
    </Card>
  )
}

function Figure({
  label,
  children,
}: {
  label: string
  children: React.ReactNode
}) {
  return (
    <div>
      <Typography variant="caption" component="div">
        {label}
      </Typography>
      <Typography>{children}</Typography>
    </div>
  )
}
