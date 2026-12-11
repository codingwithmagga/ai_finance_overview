import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import List from '@mui/material/List'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import type { DocumentTarget } from '../api/documents'
import { listObligations } from '../api/proof'
import DocumentLinks from '../documents/DocumentLinks'
import { formatMoney } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'

interface Row {
  key: string
  target: DocumentTarget
  name: string
  details: string
}

/** Contracts and active series that have no contract document yet. */
export default function ObligationSection() {
  const [revision, setRevision] = useState(0)
  const loaded = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return listObligations(signal)
      },
      [revision],
    ),
  )
  const found = loaded.value
  const contracts: Row[] = (found?.contracts ?? []).map((contract) => ({
    key: `contract-${contract.id}`,
    target: { contract_id: contract.id },
    name: contract.name,
    details: [
      contract.provider,
      contract.series_ids.length
        ? t('proof.obligations.series_count', {
            count: contract.series_ids.length,
          })
        : null,
    ]
      .filter(Boolean)
      .join(' · '),
  }))
  const series: Row[] = (found?.series ?? []).map((item) => ({
    key: `series-${item.id}`,
    target: { series_id: item.id },
    name: item.name ?? t('proof.obligations.series.unnamed'),
    details: [
      t(`recurring.interval.${item.interval}`),
      item.latest_amount_minor === null
        ? null
        : formatMoney(
            item.latest_amount_minor,
            item.currency,
            item.currency_exponent,
          ),
    ]
      .filter(Boolean)
      .join(' · '),
  }))

  return (
    <Stack spacing={2} component="section" aria-labelledby="proof-obligations">
      <Typography variant="h5" component="h2" id="proof-obligations">
        {t('proof.obligations.heading')}
      </Typography>
      <Typography>{t('proof.obligations.description')}</Typography>
      {loaded.error ? (
        <ErrorAlert
          subject={t('proof.obligations.failed')}
          error={loaded.error}
        />
      ) : !found ? (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('proof.loading')}</Typography>
        </Stack>
      ) : (
        <>
          <Rows
            label={t('proof.obligations.contracts')}
            empty={t('proof.obligations.contracts.empty')}
            rows={contracts}
            onChanged={() => setRevision((r) => r + 1)}
          />
          <Rows
            label={t('proof.obligations.series')}
            empty={t('proof.obligations.series.empty')}
            rows={series}
            onChanged={() => setRevision((r) => r + 1)}
          />
        </>
      )}
    </Stack>
  )
}

function Rows({
  label,
  empty,
  rows,
  onChanged,
}: {
  label: string
  empty: string
  rows: Row[]
  onChanged: () => void
}) {
  const [open, setOpen] = useState<string | null>(null)
  return (
    <Stack spacing={1}>
      <Typography variant="h6" component="h3">
        {label}
      </Typography>
      {rows.length === 0 ? (
        <Typography>{empty}</Typography>
      ) : (
        <List aria-label={label} dense>
          {rows.map((row) => (
            <ListItem key={row.key} sx={{ display: 'block' }}>
              <Stack
                direction={{ xs: 'column', sm: 'row' }}
                spacing={1}
                sx={{ justifyContent: 'space-between' }}
              >
                <ListItemText primary={row.name} secondary={row.details} />
                <Button
                  size="small"
                  aria-expanded={open === row.key}
                  aria-label={t('proof.obligations.documents.label', {
                    name: row.name,
                  })}
                  onClick={() => setOpen(open === row.key ? null : row.key)}
                  sx={{ alignSelf: 'flex-start' }}
                >
                  {t('proof.obligations.documents')}
                </Button>
              </Stack>
              {open === row.key && (
                <DocumentLinks
                  target={row.target}
                  defaultKind="contract"
                  onChanged={onChanged}
                />
              )}
            </ListItem>
          ))}
        </List>
      )}
    </Stack>
  )
}
