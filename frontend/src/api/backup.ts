import { json, requestFile } from './client'

// The same bounds as config.BACKUP_*_PASSPHRASE_LENGTH in the backend.
export const MIN_PASSPHRASE_LENGTH = 12
export const MAX_PASSPHRASE_LENGTH = 1024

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
