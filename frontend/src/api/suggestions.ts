/** Paperless documents suggested as receipts for one transaction. */

import { REFUSAL_CODES, request, requestNoContent } from './client'
import { CONNECTED, documentUrl, MAX_DOCUMENT_ID } from './documents'
import {
  between,
  list,
  matching,
  nullable,
  object,
  oneOf,
  text,
} from './schema'
import type { Decoded } from './schema'
import { MAX_WINDOW_DAYS } from './paperless'

export const LEVELS = [
  'amount_counterparty_date',
  'amount_date',
  'possible',
] as const
export const CRITERIA = [
  'amount',
  'amount_english',
  'original_amount',
  'correspondent',
  'remembered',
  'name_in_text',
] as const

export type Level = (typeof LEVELS)[number]
export type Criterion = (typeof CRITERIA)[number]

const suggestion = object({
  document_id: between(1, MAX_DOCUMENT_ID),
  title: text,
  document_date: matching(/^\d{4}-\d{2}-\d{2}$/),
  correspondent: nullable(text),
  level: oneOf(LEVELS),
  criteria: list(oneOf(CRITERIA)),
  /** Text from the document: shown as plain text, never as HTML. */
  passage: nullable(text),
  linked_elsewhere: between(0, Number.MAX_SAFE_INTEGER),
  url: nullable(documentUrl),
})

const suggestionList = object({
  /** "connected", or why Paperless was not asked. */
  paperless: oneOf([CONNECTED, ...REFUSAL_CODES] as const),
  /** The days searched around the date; null if nothing was searched. */
  window_days: nullable(between(1, MAX_WINDOW_DAYS)),
  suggestions: list(suggestion),
})

export type Suggestion = Decoded<typeof suggestion>
export type SuggestionList = Decoded<typeof suggestionList>

export function getSuggestions(
  transactionId: number,
  signal?: AbortSignal,
): Promise<SuggestionList> {
  return request(
    `/api/transactions/${transactionId}/document-suggestions`,
    suggestionList,
    { signal },
  )
}

/** The document does not belong to the transaction; it is not suggested again. */
export function rejectSuggestion(
  transactionId: number,
  documentId: number,
): Promise<void> {
  return requestNoContent(
    `/api/transactions/${transactionId}/document-suggestions/${documentId}/rejection`,
    { method: 'POST' },
  )
}
