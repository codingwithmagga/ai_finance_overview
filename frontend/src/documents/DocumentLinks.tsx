import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import Link from '@mui/material/Link'
import MenuItem from '@mui/material/MenuItem'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useState, type ReactNode } from 'react'

import { ApiError, type RefusalCode } from '../api/client'
import {
  CONNECTED,
  DOCUMENT_KINDS,
  getDocumentLinks,
  linkDocument,
  MAX_DOCUMENT_ID,
  unlinkDocument,
  type DocumentKind,
  type DocumentLink,
  type DocumentTarget,
} from '../api/documents'
import { formatDate } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { explain } from '../imports/messages'
import { useRequest } from '../useRequest'

// Without these settings no document can be linked; the notice says why.
const NOT_SET_UP: readonly string[] = [
  'paperless_disabled',
  'paperless_url_required',
  'paperless_token_missing',
  'keyring_unavailable',
]

interface Props {
  target: DocumentTarget
  /** Preselected kind of a new link. */
  defaultKind: DocumentKind
  /** A link was added or removed. */
  onChanged?: () => void
  /** Changes when links were added elsewhere, such as from a suggestion. */
  revision?: number
  /** A further action for a link while Paperless answers, such as reading its fields. */
  linkAction?: (link: DocumentLink) => ReactNode
}

function documentName(link: DocumentLink): string {
  return link.title ?? t('documents.untitled', { id: link.document_id })
}

function parseDocumentId(text: string): number | null {
  if (!/^\d{1,10}$/.test(text.trim())) return null
  const id = Number(text.trim())
  return id >= 1 && id <= MAX_DOCUMENT_ID ? id : null
}

/** Paperless documents linked to one transaction, series, or contract. */
export default function DocumentLinks({
  target,
  defaultKind,
  onChanged,
  revision: outside = 0,
  linkAction,
}: Props) {
  const [revision, setRevision] = useState(0)
  const targetKey = JSON.stringify(target)
  const load = useCallback(
    (signal: AbortSignal) => {
      void revision
      void outside
      return getDocumentLinks(JSON.parse(targetKey) as DocumentTarget, signal)
    },
    [targetKey, revision, outside],
  )
  const loaded = useRequest(load)
  const [documentId, setDocumentId] = useState('')
  const [kind, setKind] = useState<DocumentKind>(defaultKind)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const parsedId = parseDocumentId(documentId)
  const value = loaded.value

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    setError(null)
    try {
      await action()
      setRevision((r) => r + 1)
      onChanged?.()
      return true
    } catch (failure) {
      setError(failure)
      return false
    } finally {
      setBusy(false)
    }
  }

  async function add() {
    if (parsedId === null) return
    const linked = await run(() => linkDocument(target, parsedId, kind))
    if (linked) setDocumentId('')
  }

  return (
    <Stack spacing={1} component="section" aria-label={t('documents.heading')}>
      <Typography variant="subtitle2" component="h4">
        {t('documents.heading')}
      </Typography>
      {loaded.error ? (
        <ErrorAlert subject={t('documents.loadFailed')} error={loaded.error} />
      ) : null}
      {loaded.loading && !value && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={16} />
          <Typography variant="body2">{t('documents.loading')}</Typography>
        </Stack>
      )}
      {value && value.paperless !== CONNECTED && (
        <Notice code={value.paperless} />
      )}
      {value &&
        (value.links.length === 0 ? (
          <Typography variant="body2">{t('documents.none')}</Typography>
        ) : (
          <Stack component="ul" spacing={1} sx={{ pl: 0, m: 0, listStyle: 'none' }}>
            {value.links.map((link) => (
              <Stack
                component="li"
                key={link.id}
                direction="row"
                spacing={1}
                sx={{ alignItems: 'center', flexWrap: 'wrap' }}
              >
                <Typography sx={{ overflowWrap: 'anywhere' }}>
                  {documentName(link)}
                </Typography>
                <Typography variant="body2" color="text.secondary">
                  {[
                    t(`documents.kind.${link.kind}`),
                    link.document_date ? formatDate(link.document_date) : null,
                    t('documents.number', { id: link.document_id }),
                  ]
                    .filter(Boolean)
                    .join(', ')}
                </Typography>
                {link.missing && (
                  <Chip
                    size="small"
                    color="warning"
                    label={t('documents.missing')}
                  />
                )}
                {linkAction &&
                  value.paperless === CONNECTED &&
                  !link.missing &&
                  linkAction(link)}
                {link.url && (
                  <Link
                    href={link.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    aria-label={t('documents.open.label', {
                      name: documentName(link),
                    })}
                  >
                    {t('documents.open')}
                  </Link>
                )}
                <Button
                  size="small"
                  disabled={busy}
                  aria-label={t('documents.unlink.label', {
                    name: documentName(link),
                  })}
                  onClick={() => void run(() => unlinkDocument(link.id))}
                >
                  {t('documents.unlink')}
                </Button>
              </Stack>
            ))}
          </Stack>
        ))}
      {error ? (
        <ErrorAlert subject={t('documents.failed')} error={error} />
      ) : null}
      {value && !NOT_SET_UP.includes(value.paperless) && (
        <Stack
          direction="row"
          spacing={1}
          sx={{ alignItems: 'flex-start', flexWrap: 'wrap' }}
        >
          <TextField
            size="small"
            label={t('documents.id')}
            helperText={t('documents.id.hint')}
            value={documentId}
            onChange={(event) => setDocumentId(event.target.value)}
            error={documentId !== '' && parsedId === null}
            slotProps={{ htmlInput: { inputMode: 'numeric' } }}
          />
          <TextField
            select
            size="small"
            label={t('documents.kind')}
            value={kind}
            onChange={(event) => setKind(event.target.value as DocumentKind)}
            sx={{ minWidth: 140 }}
          >
            {DOCUMENT_KINDS.map((option) => (
              <MenuItem key={option} value={option}>
                {t(`documents.kind.${option}`)}
              </MenuItem>
            ))}
          </TextField>
          <Button
            variant="outlined"
            disabled={busy || parsedId === null}
            onClick={() => void add()}
          >
            {t('documents.link')}
          </Button>
        </Stack>
      )}
    </Stack>
  )
}

/** Why Paperless was not asked; the stored snapshots are shown anyway. */
function Notice({ code }: { code: RefusalCode }) {
  if (code === 'paperless_disabled') {
    return <Alert severity="info">{t('documents.off')}</Alert>
  }
  const { message, nextStep } = explain(
    new ApiError({ kind: 'refused', code }),
  )
  return (
    <Alert severity="info">
      {message} {nextStep} {t('documents.snapshot')}
    </Alert>
  )
}
