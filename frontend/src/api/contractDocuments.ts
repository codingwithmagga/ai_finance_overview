/** Contract documents in Paperless: suggestions and the fields they state. */

import { REFUSAL_CODES, request } from './client'
import { PAYMENT_INTERVALS, RENEWALS, UNITS } from './contracts'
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
import type { Decoded, Decoder } from './schema'

export const CONTRACT_CRITERIA = [
  'correspondent',
  'name_in_title',
  'name_in_text',
  'contract_document',
] as const
export const FIELD_STATUSES = ['found', 'ambiguous', 'missing'] as const
/** In the order the dialog shows them. */
export const FIELD_NAMES = [
  'contract_number',
  'start_date',
  'end_date',
  'minimum_term',
  'renewal',
  'notice_period',
  'price',
  'payment_interval',
] as const

export type ContractCriterion = (typeof CONTRACT_CRITERIA)[number]
export type FieldName = (typeof FIELD_NAMES)[number]
export type FieldStatus = (typeof FIELD_STATUSES)[number]

const day = matching(/^\d{4}-\d{2}-\d{2}$/)

const suggestion = object({
  document_id: between(1, MAX_DOCUMENT_ID),
  title: text,
  document_date: nullable(day),
  correspondent: nullable(text),
  criteria: list(oneOf(CONTRACT_CRITERIA)),
  /** Text from the document: shown as plain text, never as HTML. */
  passage: nullable(text),
  linked_elsewhere: between(0, Number.MAX_SAFE_INTEGER),
  url: nullable(documentUrl),
})

const suggestionList = object({
  /** "connected", or why Paperless was not asked. */
  paperless: oneOf([CONNECTED, ...REFUSAL_CODES] as const),
  suggestions: list(suggestion),
})

function field<T>(value: Decoder<T>) {
  return object({
    status: oneOf(FIELD_STATUSES),
    /** Only for a found field; ambiguous and missing ones stay empty. */
    value: nullable(value),
    /** Text from the document: shown as plain text, never as HTML. */
    passages: list(text),
  })
}

const duration = object({ count: between(0, 99_999), unit: oneOf(UNITS) })

const fields = object({
  contract_number: field(text),
  start_date: field(day),
  end_date: field(day),
  minimum_term: field(duration),
  renewal: field(
    object({ renewal: oneOf(RENEWALS), period: nullable(duration) }),
  ),
  notice_period: field(duration),
  price: field(
    object({
      amount_minor: between(0, Number.MAX_SAFE_INTEGER),
      currency: matching(/^[A-Z]{3}$/),
      currency_exponent: between(0, 3),
    }),
  ),
  payment_interval: field(oneOf(PAYMENT_INTERVALS)),
})

const fieldSuggestions = object({
  document_id: between(1, MAX_DOCUMENT_ID),
  title: nullable(text),
  fields,
})

export type ContractSuggestion = Decoded<typeof suggestion>
export type ContractSuggestionList = Decoded<typeof suggestionList>
export type DocumentFields = Decoded<typeof fields>
export type FieldSuggestions = Decoded<typeof fieldSuggestions>

export function getContractSuggestions(
  contractId: number,
  signal?: AbortSignal,
): Promise<ContractSuggestionList> {
  return request(
    `/api/contracts/${contractId}/document-suggestions`,
    suggestionList,
    { signal },
  )
}

/** What a linked document states; nothing is saved until the user confirms. */
export function getDocumentFields(
  contractId: number,
  documentId: number,
  signal?: AbortSignal,
): Promise<FieldSuggestions> {
  return request(
    `/api/contracts/${contractId}/documents/${documentId}/fields`,
    fieldSuggestions,
    { signal },
  )
}
