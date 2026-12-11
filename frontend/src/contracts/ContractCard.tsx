import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Card from '@mui/material/Card'
import CardActions from '@mui/material/CardActions'
import CardContent from '@mui/material/CardContent'
import Chip from '@mui/material/Chip'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useId, useState } from 'react'

import type { Contract } from '../api/contracts'
import ContractDocumentSuggestions from '../documents/ContractDocumentSuggestions'
import DocumentLinks from '../documents/DocumentLinks'
import { formatDate, formatMoney, formatSum } from '../format'
import { t } from '../i18n'
import { missingText, stepText } from './describe'
import DocumentFieldsDialog from './DocumentFieldsDialog'

interface Props {
  contract: Contract
  onEdit: () => void
  onDelete: () => void
  /**
   * A document was linked to the contract or unlinked from it, or values of a
   * document were taken over.
   */
  onChanged?: () => void
}

function comparisonText(contract: Contract): string | null {
  const comparison = contract.comparison
  if (comparison.status === 'different_currency') {
    return t('contracts.comparison.different_currency')
  }
  const {
    currency,
    currency_exponent: exponent,
    agreed_yearly_minor: agreed,
    paid_yearly_minor: paid,
    difference_yearly_minor: difference,
  } = comparison
  if (
    comparison.status !== 'compared' ||
    currency === null ||
    exponent === null ||
    agreed === null ||
    paid === null ||
    difference === null
  ) {
    return null
  }
  if (difference === 0) {
    return t('contracts.comparison.equal', {
      agreed: formatSum(agreed, currency, exponent),
    })
  }
  return t('contracts.comparison.compared', {
    agreed: formatSum(agreed, currency, exponent),
    paid: formatSum(paid, currency, exponent),
    // With its sign: more paid than agreed is positive.
    difference: formatMoney(difference, currency, exponent),
  })
}

function EndLine({ contract }: { contract: Contract }) {
  const { schedule } = contract
  if (schedule.end === null) return null
  const anyTime = schedule.steps.at(-1)?.kind === 'any_time'
  if (contract.status === 'active' && anyTime) {
    return (
      <Typography>
        {t('contracts.deadline.anyTime', { day: formatDate(schedule.end) })}
      </Typography>
    )
  }
  const label =
    contract.status === 'cancelled'
      ? t('contracts.end.cancelled')
      : contract.renewal === 'none'
        ? t('contracts.end.none')
        : t('contracts.end')
  return (
    <Typography>
      {label}: <strong>{formatDate(schedule.end)}</strong>
    </Typography>
  )
}

export default function ContractCard({
  contract,
  onEdit,
  onDelete,
  onChanged,
}: Props) {
  const titleId = useId()
  const documentsId = useId()
  const [showDocuments, setShowDocuments] = useState(false)
  const [revision, setRevision] = useState(0)
  const [fieldsOf, setFieldsOf] = useState<number | null>(null)
  const { schedule } = contract
  const incomplete = schedule.missing.length > 0
  const comparison = comparisonText(contract)
  const price =
    contract.price_minor !== null &&
    contract.currency !== null &&
    contract.currency_exponent !== null
      ? formatSum(
          contract.price_minor,
          contract.currency,
          contract.currency_exponent,
        )
      : null

  return (
    <Card component="article" aria-labelledby={titleId} variant="outlined">
      <CardContent>
        <Stack spacing={1}>
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
            <Typography id={titleId} variant="h6" component="h3">
              {contract.name}
            </Typography>
            <Chip size="small" label={t(`contracts.status.${contract.status}`)} />
            {contract.due_soon && (
              <Chip size="small" color="warning" label={t('contracts.dueSoon')} />
            )}
            {incomplete && (
              <Chip size="small" variant="outlined" label={t('contracts.incomplete')} />
            )}
          </Stack>
          {contract.provider && (
            <Typography variant="body2">
              {t('contracts.provider', { provider: contract.provider })}
            </Typography>
          )}
          {incomplete && (
            <Alert severity="info">
              {t('contracts.incomplete.text', { fields: missingText(contract) })}
            </Alert>
          )}
          {schedule.missed && (
            <Typography variant="body2">
              {t('contracts.missed', {
                deadline: formatDate(schedule.missed.deadline),
                end: formatDate(schedule.missed.end),
              })}
            </Typography>
          )}
          <EndLine contract={contract} />
          {schedule.deadline && (
            <Typography>
              {t('contracts.deadline')}:{' '}
              <strong>{formatDate(schedule.deadline)}</strong>
            </Typography>
          )}
          {schedule.term_over && contract.status !== 'ended' && (
            <Typography>{t('contracts.over')}</Typography>
          )}
          {schedule.steps.length > 0 && (
            <details>
              <summary>{t('contracts.steps')}</summary>
              <ol aria-label={t('contracts.steps.label', { name: contract.name })}>
                {schedule.steps.map((step, index) => (
                  <li key={index}>{stepText(step)}</li>
                ))}
              </ol>
            </details>
          )}
          {price && contract.payment_interval && (
            <Typography variant="body2">
              {t('contracts.price', {
                price,
                interval: t(`contracts.interval.${contract.payment_interval}`),
              })}
            </Typography>
          )}
          {contract.series.length > 0 && (
            <Typography variant="body2">
              {t('contracts.series', {
                names: contract.series
                  .map((s) => s.name ?? t('recurring.unnamed'))
                  .join(', '),
              })}
            </Typography>
          )}
          {comparison && <Typography variant="body2">{comparison}</Typography>}
          {showDocuments && (
            <div id={documentsId}>
              <Stack spacing={2}>
                <DocumentLinks
                  target={{ contract_id: contract.id }}
                  defaultKind="contract"
                  revision={revision}
                  onChanged={() => {
                    setRevision((r) => r + 1)
                    onChanged?.()
                  }}
                  linkAction={(link) => (
                    <Button
                      size="small"
                      aria-label={t('documentFields.open.label', {
                        name:
                          link.title ??
                          t('documents.untitled', { id: link.document_id }),
                      })}
                      onClick={() => setFieldsOf(link.document_id)}
                    >
                      {t('documentFields.open')}
                    </Button>
                  )}
                />
                <ContractDocumentSuggestions
                  contractId={contract.id}
                  revision={revision}
                  onLinked={(documentId) => {
                    setRevision((r) => r + 1)
                    onChanged?.()
                    setFieldsOf(documentId)
                  }}
                />
              </Stack>
            </div>
          )}
        </Stack>
      </CardContent>
      <CardActions>
        <Button
          onClick={onEdit}
          aria-label={t('contracts.edit.label', { name: contract.name })}
        >
          {t('contracts.edit')}
        </Button>
        <Button
          aria-expanded={showDocuments}
          aria-controls={showDocuments ? documentsId : undefined}
          aria-label={t('documents.toggle.label', { name: contract.name })}
          onClick={() => setShowDocuments(!showDocuments)}
        >
          {t('documents.toggle', { count: contract.document_count })}
        </Button>
        <Button
          color="error"
          onClick={onDelete}
          aria-label={t('contracts.delete.label', { name: contract.name })}
        >
          {t('contracts.delete')}
        </Button>
      </CardActions>
      {fieldsOf !== null && (
        <DocumentFieldsDialog
          contract={contract}
          documentId={fieldsOf}
          onClose={() => setFieldsOf(null)}
          onSaved={() => {
            setFieldsOf(null)
            onChanged?.()
          }}
        />
      )}
    </Card>
  )
}
