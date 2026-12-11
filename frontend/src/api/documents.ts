/** Links between transactions, series, or contracts and Paperless documents. */

import { json, REFUSAL_CODES, request, requestNoContent } from './client'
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
} from './schema'
import type { Decoded, Decoder } from './schema'

// The same bound as documents.MAX_DOCUMENT_ID in the backend.
export const MAX_DOCUMENT_ID = 2 ** 31 - 1
export const DOCUMENT_KINDS = ['receipt', 'contract', 'other'] as const
export const CONNECTED = 'connected'

export type DocumentKind = (typeof DOCUMENT_KINDS)[number]

export type DocumentTarget =
  | { transaction_id: number }
  | { series_id: number }
  | { contract_id: number }

/** Only http(s) links, so that a stored address can never run script. */
export const documentUrl: Decoder<string> = matching(/^https?:\/\/[^\s]+$/)

const documentLink = object({
  id: integer,
  document_id: between(1, MAX_DOCUMENT_ID),
  kind: oneOf(DOCUMENT_KINDS),
  confirmed_at: timestamp,
  title: nullable(text),
  document_date: nullable(matching(/^\d{4}-\d{2}-\d{2}$/)),
  /** True if Paperless no longer has it, null if Paperless was not asked. */
  missing: nullable(boolean),
  url: nullable(documentUrl),
})

const linkList = object({
  links: list(documentLink),
  /** "connected", or why Paperless was not asked; snapshots show either way. */
  paperless: oneOf([CONNECTED, ...REFUSAL_CODES] as const),
})

export type DocumentLink = Decoded<typeof documentLink>
export type DocumentLinkList = Decoded<typeof linkList>

function query(target: DocumentTarget): string {
  const params = new URLSearchParams()
  for (const [name, id] of Object.entries(target)) params.set(name, String(id))
  return params.toString()
}

export function getDocumentLinks(
  target: DocumentTarget,
  signal?: AbortSignal,
): Promise<DocumentLinkList> {
  return request(`/api/document-links?${query(target)}`, linkList, { signal })
}

export function linkDocument(
  target: DocumentTarget,
  documentId: number,
  kind: DocumentKind,
): Promise<DocumentLink> {
  return request(
    '/api/document-links',
    documentLink,
    json({ ...target, document_id: documentId, kind }),
  )
}

export function unlinkDocument(linkId: number): Promise<void> {
  return requestNoContent(`/api/document-links/${linkId}`, {
    method: 'DELETE',
  })
}
