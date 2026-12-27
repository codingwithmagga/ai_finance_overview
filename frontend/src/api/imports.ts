import { isoDate } from './accounts'
import { json, request, requestNoContent } from './client'
import {
  between,
  boolean,
  integer,
  list,
  matching,
  nullable,
  object,
  oneOf,
  text,
  timestamp,
  type Decoded,
} from './schema'

// The most decimal places that any currency has.
const MAX_EXPONENT = 4

const currency = matching(/^[A-Z]{3}$/)
const exponent = between(0, MAX_EXPONENT)

const details = object({
  amount_minor: integer,
  currency,
  currency_exponent: exponent,
  booking_date: nullable(isoDate),
  value_date: nullable(isoDate),
  purchase_date: nullable(isoDate),
  original_amount_minor: nullable(integer),
  original_currency: nullable(currency),
  original_currency_exponent: nullable(exponent),
  counterparty_name: nullable(text),
  counterparty_iban: nullable(text),
  purpose: nullable(text),
})

const known = object({ id: integer, transaction: details })

const entry = object({
  position: integer,
  classification: oneOf(['new', 'present', 'uncertain', 'pending']),
  transaction: details,
  match: nullable(known),
  candidates: list(known),
})

const balance = object({
  report: integer,
  status: oneOf(['verified', 'mismatch', 'not_verifiable']),
  currency: nullable(currency),
  currency_exponent: nullable(exponent),
  difference_minor: nullable(integer),
})

const notice = object({
  code: oneOf(['batch_not_split']),
  position: integer,
  file: nullable(integer),
  line: nullable(integer),
  entry: nullable(integer),
})

const preview = object({
  account_id: integer,
  profile_id: nullable(integer),
  token: text,
  has_changes: boolean,
  /** "2026-03": the months that the file can be said to be about. */
  months: list(matching(/^\d{4}-(0[1-9]|1[0-2])$/)),
  counts: object({
    new: integer,
    present: integer,
    uncertain: integer,
    pending: integer,
  }),
  replaced_pending: integer,
  balances: list(balance),
  notices: list(notice),
  entries: list(entry),
})

const importBatch = object({
  id: integer,
  account_id: integer,
  source_name: text,
  source_format: text,
  imported_at: timestamp,
  transaction_count: integer,
})

const undoPlan = object({
  removed: integer,
  kept: integer,
  manual_changes: integer,
  /** Contracts that lose a series because none of its payments would be left. */
  unlinked_contracts: list(object({ id: integer, name: text })),
  /** Series whose linked documents would go with them. */
  series_losing_documents: list(
    object({ id: integer, name: nullable(text), document_count: integer }),
  ),
})

export type TransactionDetails = Decoded<typeof details>
export type KnownTransaction = Decoded<typeof known>
export type PreviewEntry = Decoded<typeof entry>
export type Classification = PreviewEntry['classification']
export type ReportBalance = Decoded<typeof balance>
export type Preview = Decoded<typeof preview>
export type ImportBatch = Decoded<typeof importBatch>
export type UndoPlan = Decoded<typeof undoPlan>

/** A file as it is sent: its content as base64. */
export interface Upload {
  fileName: string
  content: string
}

export interface Decision {
  position: number
  /** The candidate that the entry is, or null if it is a new transaction. */
  same_as: number | null
}

function uploadBody(
  upload: Upload,
  accountId: number | null,
  profileId: number | null,
) {
  return {
    file_name: upload.fileName,
    content: upload.content,
    account_id: accountId,
    ...(profileId !== null && { profile_id: profileId }),
  }
}

/**
 * Without an account the server finds it by the IBAN in the file, and without a
 * profile it finds that of a CSV file by its header.
 */
export function previewImport(
  upload: Upload,
  accountId: number | null,
  profileId: number | null,
  signal?: AbortSignal,
): Promise<Preview> {
  const body = uploadBody(upload, accountId, profileId)
  return request('/api/imports/preview', preview, json(body, signal))
}

export function confirmImport(
  upload: Upload,
  accountId: number,
  token: string,
  decisions: Decision[],
  profileId: number | null,
  /** Covers the whole month instead of the days with bookings. */
  month: string | null = null,
): Promise<ImportBatch> {
  const body = {
    ...uploadBody(upload, accountId, profileId),
    token,
    decisions,
    ...(month !== null && { month }),
  }
  return request('/api/imports', importBatch, json(body))
}

export function listImports(signal?: AbortSignal): Promise<ImportBatch[]> {
  return request('/api/imports', list(importBatch), { signal })
}

export function previewUndo(
  id: number,
  signal?: AbortSignal,
): Promise<UndoPlan> {
  return request(`/api/imports/${id}/undo`, undoPlan, { signal })
}

export function undoImport(
  id: number,
  discardManualChanges: boolean,
): Promise<void> {
  const query = discardManualChanges ? '?discard_manual_changes=true' : ''
  return requestNoContent(`/api/imports/${id}${query}`, { method: 'DELETE' })
}
