/** Settings and the connection test of the optional Paperless-ngx instance. */

import { json, request, requestNoContent } from './client'
import { between, boolean, matching, nullable, object, text } from './schema'
import type { Decoded } from './schema'

// The same bounds as config.PAPERLESS_MAX_* in the backend.
export const MAX_URL_LENGTH = 500
export const MAX_TOKEN_LENGTH = 256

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

export type PaperlessSettings = Decoded<typeof settings>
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
