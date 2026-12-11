/** Settings and the connection test of the optional Paperless-ngx instance. */

import { json, request, requestNoContent } from './client'
import {
  between,
  boolean,
  integer,
  list,
  matching,
  nullable,
  object,
  text,
} from './schema'
import type { Decoded } from './schema'

// The same bounds as config.PAPERLESS_MAX_* in the backend.
export const MAX_URL_LENGTH = 500
export const MAX_TOKEN_LENGTH = 256
export const MAX_WINDOW_DAYS = 366
export const MAX_EXCLUDED = 200
const MAX_PAPERLESS_ID = 2 ** 31 - 1

const settings = object({
  enabled: boolean,
  base_url: nullable(text),
  /** Whether the address is another computer; it was confirmed when saved. */
  remote: boolean,
  /** The token itself never leaves the backend. */
  token_stored: boolean,
})

const connection = object({
  version: nullable(matching(/^[0-9A-Za-z.+-]{1,32}$/)),
  document_count: between(0, Number.MAX_SAFE_INTEGER),
})

const paperlessId = between(1, MAX_PAPERLESS_ID)

const suggestionSettings = object({
  /** Such as bank statements, which list every amount. */
  excluded_tags: list(paperlessId),
  excluded_document_types: list(paperlessId),
  window_days: between(1, MAX_WINDOW_DAYS),
  /** For payments of a yearly series, whose invoices often come early. */
  yearly_window_days: between(1, MAX_WINDOW_DAYS),
})

const contractDocumentSettings = object({
  /** None chosen: any document may be a contract document. */
  tags: list(paperlessId),
  document_types: list(paperlessId),
})

const choice = object({ id: integer, name: text })

const choices = object({
  tags: list(choice),
  document_types: list(choice),
})

export type PaperlessSettings = Decoded<typeof settings>
export type SuggestionSettings = Decoded<typeof suggestionSettings>
export type ContractDocumentSettings = Decoded<typeof contractDocumentSettings>
export type Choice = Decoded<typeof choice>
export type Choices = Decoded<typeof choices>
export type ConnectionTest = Decoded<typeof connection>

export interface SettingsChange {
  enabled: boolean
  base_url: string | null
  confirm_remote: boolean
  /** Left out to keep the stored token. */
  token?: string
}

export function getPaperless(signal?: AbortSignal): Promise<PaperlessSettings> {
  return request('/api/paperless', settings, { signal })
}

export function savePaperless(
  change: SettingsChange,
): Promise<PaperlessSettings> {
  return request('/api/paperless', settings, { ...json(change), method: 'PUT' })
}

export function deletePaperlessToken(): Promise<void> {
  return requestNoContent('/api/paperless/token', { method: 'DELETE' })
}

/** Only the backend talks to Paperless; this asks it to try. */
export function testPaperless(): Promise<ConnectionTest> {
  return request('/api/paperless/test', connection, json({}))
}

export function getSuggestionSettings(
  signal?: AbortSignal,
): Promise<SuggestionSettings> {
  return request('/api/paperless/suggestion-settings', suggestionSettings, {
    signal,
  })
}

export function saveSuggestionSettings(
  change: SuggestionSettings,
): Promise<SuggestionSettings> {
  return request('/api/paperless/suggestion-settings', suggestionSettings, {
    ...json(change),
    method: 'PUT',
  })
}

export function getContractDocumentSettings(
  signal?: AbortSignal,
): Promise<ContractDocumentSettings> {
  return request(
    '/api/paperless/contract-document-settings',
    contractDocumentSettings,
    { signal },
  )
}

export function saveContractDocumentSettings(
  change: ContractDocumentSettings,
): Promise<ContractDocumentSettings> {
  return request(
    '/api/paperless/contract-document-settings',
    contractDocumentSettings,
    { ...json(change), method: 'PUT' },
  )
}

/** The tags and document types of Paperless, read through the backend. */
export function getChoices(signal?: AbortSignal): Promise<Choices> {
  return request('/api/paperless/choices', choices, { signal })
}
