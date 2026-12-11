import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import Link from '@mui/material/Link'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import { ApiError, type RefusalCode } from '../api/client'
import { CONNECTED, linkDocument } from '../api/documents'
import {
  getSuggestions,
  rejectSuggestion,
  type Suggestion,
} from '../api/suggestions'
import { formatDate } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { explain } from '../imports/messages'
import { useRequest } from '../useRequest'

interface Props {
  transactionId: number
  /** Changes when the links of the transaction changed elsewhere. */
  revision: number
  /** A suggestion was linked. */
  onLinked: () => void
}

/** Paperless documents that may be receipts of a transaction; never linked automatically. */
export default function ReceiptSuggestions({
  transactionId,
  revision,
  onLinked,
}: Props) {
  const [rejected, setRejected] = useState(0)
  const load = useCallback(
    (signal: AbortSignal) => {
      void revision
      void rejected
      return getSuggestions(transactionId, signal)
    },
    [transactionId, revision, rejected],
  )
  const loaded = useRequest(load)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const value = loaded.value

  async function run(action: () => Promise<unknown>, after: () => void) {
    setBusy(true)
    setError(null)
    try {
      await action()
      after()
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
      aria-label={t('suggestions.heading')}
    >
      <Typography variant="subtitle2" component="h4">
        {t('suggestions.heading')}
      </Typography>
      {loaded.error ? (
        <ErrorAlert subject={t('suggestions.loadFailed')} error={loaded.error} />
      ) : null}
      {loaded.loading && !value && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={16} />
          <Typography variant="body2">{t('suggestions.loading')}</Typography>
        </Stack>
      )}
      {value && value.paperless !== CONNECTED && (
        <Unavailable code={value.paperless} />
      )}
      {value &&
        value.paperless === CONNECTED &&
        value.suggestions.length === 0 && (
          <Typography variant="body2">
            {value.window_days === null
              ? t('suggestions.noDate')
              : t('suggestions.none', { days: value.window_days })}
          </Typography>
        )}
      {value && value.suggestions.length > 0 && (
        <>
          <Typography variant="body2" color="text.secondary">
            {t('suggestions.hint')}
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
                onLink={() =>
                  void run(
                    () =>
                      linkDocument(
                        { transaction_id: transactionId },
                        suggestion.document_id,
                        'receipt',
                      ),
                    onLinked,
                  )
                }
                onReject={() =>
                  void run(
                    () =>
                      rejectSuggestion(transactionId, suggestion.document_id),
                    () => setRejected((r) => r + 1),
                  )
                }
              />
            ))}
          </Stack>
        </>
      )}
      {error ? (
        <ErrorAlert subject={t('suggestions.failed')} error={error} />
      ) : null}
    </Stack>
  )
}

function SuggestionItem({
  suggestion,
  busy,
  onLink,
  onReject,
}: {
  suggestion: Suggestion
  busy: boolean
  onLink: () => void
  onReject: () => void
}) {
  const name = suggestion.title || t('documents.untitled', {
    id: suggestion.document_id,
  })
  return (
    <Stack component="li" spacing={0.5} aria-label={name}>
      <Stack
        direction="row"
        spacing={1}
        sx={{ alignItems: 'center', flexWrap: 'wrap' }}
      >
        <Typography sx={{ overflowWrap: 'anywhere' }}>{name}</Typography>
        <Chip
          size="small"
          variant="outlined"
          color={suggestion.level === 'possible' ? 'default' : 'primary'}
          label={t(`suggestions.level.${suggestion.level}`)}
        />
      </Stack>
      <Typography variant="body2" color="text.secondary">
        {[
          formatDate(suggestion.document_date),
          suggestion.correspondent,
          t('documents.number', { id: suggestion.document_id }),
        ]
          .filter(Boolean)
          .join(', ')}
      </Typography>
      <Typography variant="body2">
        {t('suggestions.criteria', {
          list: [
            ...suggestion.criteria.map((c) => t(`suggestions.criterion.${c}`)),
            t('suggestions.criterion.date'),
          ].join(', '),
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
          aria-label={t('suggestions.link.label', { name })}
          onClick={onLink}
        >
          {t('suggestions.link')}
        </Button>
        <Button
          size="small"
          disabled={busy}
          aria-label={t('suggestions.reject.label', { name })}
          onClick={onReject}
        >
          {t('suggestions.reject')}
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

/** Why there are no suggestions; everything else keeps working. */
function Unavailable({ code }: { code: RefusalCode }) {
  if (code === 'paperless_disabled') {
    return <Alert severity="info">{t('suggestions.off')}</Alert>
  }
  const { message, nextStep } = explain(
    new ApiError({ kind: 'refused', code }),
  )
  return (
    <Alert severity="info">
      {message} {nextStep} {t('suggestions.unavailable')}
    </Alert>
  )
}
