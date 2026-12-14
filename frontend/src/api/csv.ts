/** The profiles that describe CSV exports. */

import { json, request, requestNoContent } from './client'
import {
  integer,
  list,
  nullable,
  object,
  oneOf,
  text,
  type Decoded,
} from './schema'

export const ENCODINGS = [
  'utf-8',
  'utf-16',
  'windows-1252',
  'iso-8859-15',
] as const
export const DELIMITERS = [';', ',', '\t', '|'] as const
export const DATE_FORMATS = [
  'DD.MM.YYYY',
  'DD.MM.YY',
  'YYYY-MM-DD',
  'DD/MM/YYYY',
  'MM/DD/YYYY',
] as const
export const DECIMAL_SEPARATORS = [',', '.'] as const

export type Encoding = (typeof ENCODINGS)[number]
export type Delimiter = (typeof DELIMITERS)[number]
export type DateFormat = (typeof DATE_FORMATS)[number]
export type DecimalSeparator = (typeof DECIMAL_SEPARATORS)[number]

/** A profile as the server expects it. Columns are named as in the header. */
export interface CsvProfile {
  /** Set for a spreadsheet, which has neither delimiter nor encoding. */
  sheet: string | null
  delimiter: Delimiter | null
  encoding: Encoding | null
  header: string[]
  date_format: DateFormat
  decimal_separator: DecimalSeparator
  columns: {
    booking_date: string
    value_date: string | null
    counterparty_name: string | null
    counterparty_iban: string | null
    purpose: string[]
    end_to_end_reference: string | null
    mandate_reference: string | null
    creditor_id: string | null
    bank_reference: string | null
    account_iban: string | null
    purchase_date: string | null
    original_amount: string | null
    original_currency: string | null
  }
  amount:
    | { kind: 'signed'; column: string; positive_is_outgoing: boolean }
    | {
        kind: 'indicator'
        column: string
        indicator: string
        outgoing: string
        incoming: string
      }
    | { kind: 'split'; debit: string; credit: string }
  currency: { column: string } | { code: string }
  /**
   * Booked is null if the status is the booking date column: it holds a word
   * for pending rows and a date otherwise.
   */
  status: { column: string; booked: string | null; pending: string } | null
  /** Whether the rows end at the first blank row after the header. */
  ends_at_blank_row: boolean
}

// The app shows the name only, so nothing else is checked or kept.
const savedProfile = object({ id: integer, name: text })

const inspection = object({
  /** Null for a spreadsheet, which names its sheets instead. */
  encoding: nullable(oneOf(ENCODINGS)),
  delimiter: nullable(oneOf(DELIMITERS)),
  sheets: list(text),
  sheet: nullable(text),
  rows: list(object({ line: integer, fields: list(text) })),
})

export type SavedProfile = Decoded<typeof savedProfile>
export type Inspection = Decoded<typeof inspection>

export function listProfiles(signal?: AbortSignal): Promise<SavedProfile[]> {
  return request('/api/csv/profiles', list(savedProfile), { signal })
}

/** The server saves it only if it reads the whole file. */
export function createProfile(
  name: string,
  profile: CsvProfile,
  content: string,
): Promise<SavedProfile> {
  const body = { name, profile, content }
  return request('/api/csv/profiles', savedProfile, json(body))
}

export function deleteProfile(id: number): Promise<void> {
  return requestNoContent(`/api/csv/profiles/${id}`, { method: 'DELETE' })
}

/** The first rows of a file. The server suggests whatever is not given. */
export function inspectFile(
  content: string,
  settings: { encoding?: Encoding; delimiter?: Delimiter; sheet?: string },
  signal?: AbortSignal,
): Promise<Inspection> {
  const body = { content, ...settings }
  return request('/api/csv/inspect', inspection, json(body, signal))
}
