import { json, request, requestFile } from './client'
import {
  between,
  boolean,
  matching,
  nullable,
  object,
  oneOf,
  text,
  timestamp,
  type Decoded,
} from './schema'

// The same bounds as config.BACKUP_*_PASSPHRASE_LENGTH in the backend.
export const MIN_PASSPHRASE_LENGTH = 12
export const MAX_PASSPHRASE_LENGTH = 1024
// The same bound as config.AUTOMATIC_BACKUP_MAX_KEEP.
export const MAX_KEEP = 100

export const INTERVALS = ['daily', 'weekly'] as const

/** Why an automatic backup failed; the same codes as in the backend. */
export const BACKUP_PROBLEMS = [
  'backup_folder_required',
  'backup_folder_not_absolute',
  'backup_folder_missing',
  'backup_folder_not_writable',
  'backup_folder_in_repository',
  'backup_passphrase_required',
  'keyring_unavailable',
  'backup_disk_full',
  'backup_write_failed',
  'backup_check_failed',
] as const

const automatic = object({
  enabled: boolean,
  folder: nullable(text),
  interval: oneOf(INTERVALS),
  keep: between(1, MAX_KEEP),
  passphrase_stored: boolean,
  last_backup_at: nullable(timestamp),
  last_backup_file: nullable(
    matching(/^finanzuebersicht-auto-\d{4}-\d{2}-\d{2}T\d{6}Z\.backup$/),
  ),
  current_at: nullable(timestamp),
  last_attempt_at: nullable(timestamp),
  last_problem: nullable(oneOf(BACKUP_PROBLEMS)),
  stale: boolean,
  same_filesystem: boolean,
})

export type Interval = (typeof INTERVALS)[number]
export type AutomaticBackup = Decoded<typeof automatic>

export interface AutomaticBackupChange {
  enabled: boolean
  folder: string | null
  interval: Interval
  keep: number
  /** Left out to keep the stored one. */
  passphrase?: string
}

const FILE_NAME = /^finanzuebersicht-\d{4}-\d{2}-\d{2}\.backup$/

/** An encrypted backup of all data, protected by the passphrase. */
export function downloadBackup(
  passphrase: string,
  signal?: AbortSignal,
): Promise<{ name: string; content: Blob }> {
  return requestFile('/api/backup', json({ passphrase }, signal), (name) =>
    FILE_NAME.test(name),
  )
}

export function readAutomaticBackup(
  signal?: AbortSignal,
): Promise<AutomaticBackup> {
  return request('/api/backup/automatic', automatic, { signal })
}

export function changeAutomaticBackup(
  change: AutomaticBackupChange,
): Promise<AutomaticBackup> {
  return request('/api/backup/automatic', automatic, {
    ...json(change),
    method: 'PUT',
  })
}

/** Writes a backup now, even if nothing changed since the last one. */
export function runAutomaticBackup(): Promise<AutomaticBackup> {
  return request('/api/backup/automatic/run', automatic, json({}))
}
