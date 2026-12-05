import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { fakeServer } from '../test/server'
import BackupPage from './BackupPage'

const BACKUP = 'POST /api/backup'
const PASSPHRASE = 'invented passphrase'
const FILE_NAME = 'finanzuebersicht-2026-07-05.backup'

function backupFile(headers: Record<string, string> = {}) {
  return () => ({
    file: 'invented encrypted bytes',
    headers: {
      'Content-Type': 'application/octet-stream',
      'Content-Disposition': `attachment; filename="${FILE_NAME}"`,
      ...headers,
    },
  })
}

let saved: string[]

beforeEach(() => {
  saved = []
  vi.stubGlobal('URL', {
    ...URL,
    createObjectURL: vi.fn(() => 'blob:invented'),
    revokeObjectURL: vi.fn(),
  })
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(
    function (this: HTMLAnchorElement) {
      saved.push(this.download)
    },
  )
})

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

function enter(first: string, second = first) {
  fireEvent.change(screen.getByLabelText('Passphrase', { exact: true }), {
    target: { value: first },
  })
  fireEvent.change(screen.getByLabelText('Passphrase wiederholen'), {
    target: { value: second },
  })
}

function download() {
  fireEvent.click(screen.getByRole('button', { name: 'Sicherung herunterladen' }))
}

describe('backup page', () => {
  it('downloads a backup protected by the passphrase', async () => {
    const server = fakeServer({ [BACKUP]: backupFile() })
    render(<BackupPage />)

    enter(PASSPHRASE)
    download()

    expect(await screen.findByText(new RegExp(FILE_NAME))).toBeInTheDocument()
    expect(server.sent(BACKUP)).toEqual([{ passphrase: PASSPHRASE }])
    expect(saved).toEqual([FILE_NAME])
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:invented')
    // The passphrase is not kept on the page.
    expect(screen.getByLabelText('Passphrase', { exact: true })).toHaveValue('')
  })

  it('explains how to restore a backup', () => {
    fakeServer()
    render(<BackupPage />)

    expect(screen.getByText(/--restore/)).toBeInTheDocument()
  })

  it.each([
    ['too short', 'short', 'short', /mindestens 12 Zeichen/],
    ['blank', ' '.repeat(14), ' '.repeat(14), /nicht nur aus Leerzeichen/],
    ['different', PASSPHRASE, `${PASSPHRASE}!`, /stimmen nicht überein/],
  ])('refuses a %s passphrase before asking the server', async (_, first, second, message) => {
    const server = fakeServer({ [BACKUP]: backupFile() })
    render(<BackupPage />)

    enter(first, second)
    download()

    expect(await screen.findByText(message)).toBeInTheDocument()
    expect(server.sent(BACKUP)).toEqual([])
    expect(saved).toEqual([])
  })

  it('is a form, so that Enter in a field starts the download', async () => {
    const server = fakeServer({ [BACKUP]: backupFile() })
    render(<BackupPage />)

    enter(PASSPHRASE)
    fireEvent.submit(screen.getByRole('form', { name: 'Sicherung erstellen' }))

    expect(await screen.findByText(new RegExp(FILE_NAME))).toBeInTheDocument()
    expect(server.sent(BACKUP)).toHaveLength(1)
  })

  it.each([
    ['another content type', { 'Content-Type': 'application/json' }],
    ['an unexpected file name', { 'Content-Disposition': 'attachment; filename="../x"' }],
    ['no file name', { 'Content-Disposition': 'inline' }],
  ])('rejects a response with %s', async (_, headers) => {
    fakeServer({ [BACKUP]: backupFile(headers) })
    render(<BackupPage />)

    enter(PASSPHRASE)
    download()

    expect(await screen.findByText(/Sicherung konnte nicht erstellt werden/)).toBeInTheDocument()
    expect(saved).toEqual([])
  })

  it('reports an unreachable server', async () => {
    fakeServer({ [BACKUP]: () => 'offline' })
    render(<BackupPage />)

    enter(PASSPHRASE)
    download()

    expect(await screen.findByText(/nicht erreichbar/)).toBeInTheDocument()
    expect(saved).toEqual([])
  })
})
