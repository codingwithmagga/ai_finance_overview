/** Requests to the app's own API, with every answer checked. */

import { integer, nullable, object, oneOf, text, type Decoder } from './schema'
import type { Decoded } from './schema'

export const REFUSAL_CODES = [
  'account_not_found',
  'transaction_not_found',
  'import_not_found',
  'account_required',
  'account_mismatch',
  'account_type_mismatch',
  'several_accounts',
  'preview_outdated',
  'balance_mismatch',
  'nothing_to_import',
  'invalid_decisions',
  'invalid_month',
  'manual_changes',
  'request_too_large',
  'profile_required',
  'several_profiles',
  'profile_not_found',
  'category_not_found',
  'category_name_taken',
  'category_too_deep',
  'invalid_replacement',
  'invalid_merge_target',
  'category_changed',
  'rule_not_found',
  'invalid_order',
  'too_many_rules',
  'transfer_not_found',
  'already_linked',
  'invalid_transfer',
  'series_not_found',
  'already_in_series',
  'invalid_series',
  'not_confirmed',
  'contract_not_found',
  'series_not_confirmed',
  'series_linked',
  'invalid_price',
  'invalid_cost',
  'cost_not_allowed',
  'invalid_isin',
  'isin_not_allowed',
  'security_not_found',
  'invalid_contract_sum',
  'keyring_unavailable',
  'invalid_paperless_url',
  'insecure_paperless_url',
  'remote_not_confirmed',
  'paperless_url_required',
  'paperless_disabled',
  'paperless_token_missing',
  'paperless_unreachable',
  'paperless_timeout',
  'paperless_certificate',
  'paperless_redirect',
  'paperless_token_rejected',
  'paperless_forbidden',
  'paperless_not_found',
  'paperless_unsupported_version',
  'paperless_unexpected_status',
  'paperless_response_too_large',
  'paperless_invalid_response',
  'document_not_found',
  'document_link_not_found',
  'document_already_linked',
  'invalid_document_target',
  'proof_exemption_not_found',
  'not_a_gap',
  'nothing_covered',
  'already_covered',
  'day_not_over',
  'empty_period_not_found',
  'account_type_locked',
  'account_changed',
  'backup_folder_required',
  'backup_folder_not_absolute',
  'backup_folder_missing',
  'backup_folder_not_writable',
  'backup_folder_in_repository',
  'backup_passphrase_required',
  'prices_disabled',
  'prices_key_missing',
  'prices_unreachable',
  'prices_timeout',
  'prices_certificate',
  'prices_redirect',
  'prices_key_rejected',
  'prices_limit_reached',
  'prices_unexpected_status',
  'prices_response_too_large',
  'prices_invalid_response',
  'local_model_disabled',
  'local_model_too_many_categories',
  'local_model_failed',
  'local_model_unreachable',
  'local_model_timeout',
  'local_model_not_installed',
  'local_model_not_local',
  'local_model_unexpected_status',
  'local_model_invalid_response',
  'suggestion_not_found',
] as const

export const FILE_PROBLEMS = [
  'not_well_formed',
  'dtd_not_allowed',
  'unsupported_format',
  'missing_element',
  'duplicate_element',
  'unexpected_element',
  'invalid_value',
  'unsupported_status',
  'file_too_large',
  'too_complex',
  'damaged_archive',
  'unsupported_archive',
  'encrypted_archive',
  'empty_archive',
  'archive_too_large',
  'too_many_files',
  'empty_file',
  'invalid_encoding',
  'invalid_csv',
  'header_not_found',
  'ambiguous_header',
  'column_count',
  'invalid_date',
  'invalid_amount',
  'ambiguous_amount',
  'unknown_transaction_type',
] as const

const location = object({
  file: nullable(integer),
  line: nullable(integer),
  column: nullable(integer),
  entry: nullable(integer),
  element: nullable(text),
})

const refusal = object({ detail: oneOf(REFUSAL_CODES) })

const invalidFile = object({
  detail: object({
    code: oneOf(['invalid_file']),
    problem: oneOf(FILE_PROBLEMS),
    location,
  }),
})

export type RefusalCode = (typeof REFUSAL_CODES)[number]
export type FileProblem = (typeof FILE_PROBLEMS)[number]
export type FileLocation = Decoded<typeof location>

export type Failure =
  | { kind: 'unreachable' }
  | { kind: 'invalid_response' }
  | { kind: 'refused'; code: RefusalCode }
  | { kind: 'invalid_file'; problem: FileProblem; location: FileLocation }
  | { kind: 'server'; status: number }

export class ApiError extends Error {
  readonly failure: Failure

  constructor(failure: Failure) {
    super(`API request failed: ${failure.kind}`)
    this.failure = failure
  }
}

async function send(path: string, init: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(path, init)
  } catch (error) {
    if (init.signal?.aborted) throw error
    throw new ApiError({ kind: 'unreachable' })
  }
  if (!response.ok) throw new ApiError(await describe(response))
  return response
}

/** Why the server refused. Anything unknown counts as a server error. */
async function describe(response: Response): Promise<Failure> {
  const body: unknown = await response.json().catch(() => null)
  const known = attempt(refusal, body)
  if (known) return { kind: 'refused', code: known.detail }
  const file = attempt(invalidFile, body)
  if (file) {
    const { problem, location } = file.detail
    return { kind: 'invalid_file', problem, location }
  }
  return { kind: 'server', status: response.status }
}

function attempt<T>(decode: Decoder<T>, value: unknown): T | null {
  try {
    return decode(value)
  } catch {
    return null
  }
}

export async function request<T>(
  path: string,
  decode: Decoder<T>,
  init: RequestInit = {},
): Promise<T> {
  const response = await send(path, init)
  try {
    const body: unknown = await response.json()
    return decode(body)
  } catch (error) {
    if (init.signal?.aborted) throw error
    throw new ApiError({ kind: 'invalid_response' })
  }
}

/** For requests that are answered without content. */
export async function requestNoContent(
  path: string,
  init: RequestInit,
): Promise<void> {
  await send(path, init)
}

export function json(body: unknown, signal?: AbortSignal): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  }
}

const ATTACHMENT = /^attachment; filename="([^"/\\]+)"$/

/**
 * For requests that are answered with a file to save. The file name comes
 * from the server and must pass `acceptName`.
 */
export async function requestFile(
  path: string,
  init: RequestInit,
  acceptName: (name: string) => boolean,
): Promise<{ name: string; content: Blob }> {
  const response = await send(path, init)
  const type = response.headers.get('Content-Type')
  const disposition = response.headers.get('Content-Disposition') ?? ''
  const name = ATTACHMENT.exec(disposition)?.[1]
  if (type !== 'application/octet-stream' || !name || !acceptName(name)) {
    throw new ApiError({ kind: 'invalid_response' })
  }
  try {
    return { name, content: await response.blob() }
  } catch (error) {
    if (init.signal?.aborted) throw error
    throw new ApiError({ kind: 'invalid_response' })
  }
}
