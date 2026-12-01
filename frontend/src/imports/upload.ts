import type { Upload } from '../api/imports'

/** Why a file cannot even be sent. */
export class FileUnusable extends Error {
  readonly kind: 'empty_file' | 'unreadable_file'

  constructor(kind: 'empty_file' | 'unreadable_file') {
    super(kind)
    this.kind = kind
  }
}

/** Reads a file into memory, as it is sent to the server. */
export function readUpload(file: File): Promise<Upload> {
  if (file.size === 0) {
    return Promise.reject(new FileUnusable('empty_file'))
  }
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = () => reject(new FileUnusable('unreadable_file'))
    reader.onload = () => {
      // "data:<type>;base64,<content>"
      const url = String(reader.result)
      const content = url.slice(url.indexOf(',') + 1)
      resolve({ fileName: file.name, content })
    }
    reader.readAsDataURL(file)
  })
}
