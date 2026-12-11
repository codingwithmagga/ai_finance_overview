import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Link from '@mui/material/Link'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import { ApiError, type RefusalCode } from '../api/client'
import {
  getContractSuggestions,
  type ContractSuggestion,
} from '../api/contractDocuments'
import { CONNECTED, linkDocument } from '../api/documents'
import { formatDate } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { explain } from '../imports/messages'
import { useRequest } from '../useRequest'

interface Props {
  contractId: number
  /** Changes when the links of the contract changed elsewhere. */
  revision: number
  /** A suggestion was linked as contract document. */
  onLinked: (documentId: number) => void
}

/** Paperless documents that may be the contract itself; never linked automatically. */
export default function ContractDocumentSuggestions({
  contractId,
  revision,
  onLinked,
}: Props) {
  const load = useCallback(
    (signal: AbortSignal) => {
      void revision
      return getContractSuggestions(contractId, signal)
    },
    [contractId, revision],
  )
  const loaded = useRequest(load)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const value = loaded.value

  async function link(documentId: number) {
    setBusy(true)
    setError(null)
    try {
      await linkDocument({ contract_id: contractId }, documentId, 'contract')
      onLinked(documentId)
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Stack
      spacing={1}
      component="section"
      aria-label={t('contractSuggestions.heading')}
    >
      <Typography variant="subtitle2" component="h4">
        {t('contractSuggestions.heading')}
      </Typography>
      {loaded.error ? (
        <ErrorAlert
          subject={t('contractSuggestions.loadFailed')}
          error={loaded.error}
        />
      ) : null}
      {loaded.loading && !value && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={16} />
          <Typography variant="body2">
            {t('contractSuggestions.loading')}
          </Typography>
        </Stack>
      )}
      {value && value.paperless !== CONNECTED && (
        <Unavailable code={value.paperless} />
      )}
      {value &&
        value.paperless === CONNECTED &&
        value.suggestions.length === 0 && (
          <Typography variant="body2">{t('contractSuggestions.none')}</Typography>
        )}
      {value && value.suggestions.length > 0 && (
        <>
          <Typography variant="body2" color="text.secondary">
            {t('contractSuggestions.hint')}
          </Typography>
          <Stack
            component="ul"
            spacing={1.5}
            sx={{ pl: 0, m: 0, listStyle: 'none' }}
          >
            {value.suggestions.map((suggestion) => (
              <SuggestionItem
                key={suggestion.document_id}
                suggestion={suggestion}
                busy={busy}
                onLink={() => void link(suggestion.document_id)}
              />
            ))}
          </Stack>
        </>
      )}
      {error ? (
        <ErrorAlert subject={t('contractSuggestions.failed')} error={error} />
      ) : null}
    </Stack>
  )
}

function SuggestionItem({
  suggestion,
  busy,
  onLink,
}: {
  suggestion: ContractSuggestion
  busy: boolean
  onLink: () => void
}) {
  const name =
    suggestion.title ||
    t('documents.untitled', { id: suggestion.document_id })
  return (
    <Stack component="li" spacing={0.5} aria-label={name}>
      <Typography sx={{ overflowWrap: 'anywhere' }}>{name}</Typography>
      <Typography variant="body2" color="text.secondary">
        {[
          suggestion.document_date
            ? formatDate(suggestion.document_date)
            : null,
          suggestion.correspondent,
          t('documents.number', { id: suggestion.document_id }),
        ]
          .filter(Boolean)
          .join(', ')}
      </Typography>
      <Typography variant="body2">
        {t('suggestions.criteria', {
          list: suggestion.criteria
            .map((c) => t(`contractSuggestions.criterion.${c}`))
            .join(', '),
        })}
      </Typography>
      {suggestion.passage !== null && (
        <Typography
          variant="body2"
          component="blockquote"
          aria-label={t('suggestions.passage')}
          sx={{
            m: 0,
            pl: 1,
            borderLeft: 2,
            borderColor: 'divider',
            overflowWrap: 'anywhere',
            fontFamily: 'monospace',
          }}
        >
          {/* React escapes it: document text is never rendered as HTML. */}
          {suggestion.passage}
        </Typography>
      )}
      {suggestion.linked_elsewhere > 0 && (
        <Alert severity="info" sx={{ py: 0 }}>
          {t('suggestions.linkedElsewhere', {
            count: suggestion.linked_elsewhere,
          })}
        </Alert>
      )}
      <Stack
        direction="row"
        spacing={1}
        sx={{ alignItems: 'center', flexWrap: 'wrap' }}
      >
        <Button
          size="small"
          variant="outlined"
          disabled={busy}
          aria-label={t('contractSuggestions.link.label', { name })}
          onClick={onLink}
        >
          {t('contractSuggestions.link')}
        </Button>
        {suggestion.url && (
          <Link
            href={suggestion.url}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={t('documents.open.label', { name })}
          >
            {t('documents.open')}
          </Link>
        )}
      </Stack>
    </Stack>
  )
}

/** Why there are no suggestions; the contract works without them. */
function Unavailable({ code }: { code: RefusalCode }) {
  if (code === 'paperless_disabled') {
    return <Alert severity="info">{t('contractSuggestions.off')}</Alert>
  }
  const { message, nextStep } = explain(
    new ApiError({ kind: 'refused', code }),
  )
  return (
    <Alert severity="info">
      {message} {nextStep} {t('contractSuggestions.unavailable')}
    </Alert>
  )
}
