import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { formatDateTime } from '../format'
import { automaticBackup } from '../test/data'
import { fakeServer } from '../test/server'
import AutomaticBackup from './AutomaticBackup'

const READ = 'GET /api/backup/automatic'
const SAVE = 'PUT /api/backup/automatic'
const RUN = 'POST /api/backup/automatic/run'
const PASSPHRASE = 'invented passphrase'
const FILE = 'finanzuebersicht-auto-2026-07-05T083000Z.backup'

const ON = {
  enabled: true,
  folder: '/media/erfunden',
  passphrase_stored: true,
  last_backup_at: '2026-07-05T08:30:00+00:00',
  last_backup_file: FILE,
  current_at: '2026-07-05T08:30:00+00:00',
  last_attempt_at: '2026-07-05T08:30:00+00:00',
}

async function form() {
  return within(
    await screen.findByRole('form', {
      name: 'Automatische Sicherung einrichten',
    }),
  )
}

function type(scope: ReturnType<typeof within>, label: string, value: string) {
  fireEvent.change(scope.getByLabelText(label), { target: { value } })
}

describe('automatic backups', () => {
  it('are off at first and ask for nothing', async () => {
    fakeServer()
    render(<AutomaticBackup />)

    const settings = await form()
    expect(screen.getByText(/ist ausgeschaltet/)).toBeInTheDocument()
    expect(settings.getByLabelText('Ordner')).toBeDisabled()
    expect(settings.queryByLabelText(/^Passphrase/)).not.toBeInTheDocument()
  })

  it('are switched on with a folder and a passphrase that is not sent back', async () => {
    let stored = false
    const server = fakeServer({
      [READ]: () => ({ body: automaticBackup(stored ? ON : {}) }),
      [SAVE]: () => {
        stored = true
        return { body: automaticBackup(ON) }
      },
    })
    render(<AutomaticBackup />)

    const settings = await form()
    fireEvent.click(
      settings.getByRole('switch', { name: 'Automatisch sichern' }),
    )
    expect(
      settings.getByText(/zusätzlich an einem anderen Ort/),
    ).toBeInTheDocument()
    type(settings, 'Ordner', ' /media/erfunden ')
    type(settings, 'Intervall', 'weekly')
    type(settings, 'Anzahl aufbewahrter Sicherungen', '3')
    type(settings, 'Passphrase *', PASSPHRASE)
    type(settings, 'Passphrase wiederholen', PASSPHRASE)
    fireEvent.click(settings.getByRole('button', { name: 'Speichern' }))

    expect(
      await screen.findByText(
        `Letzte Sicherung: ${formatDateTime(ON.last_backup_at)} (${FILE})`,
      ),
    ).toBeInTheDocument()
    expect(server.sent(SAVE)).toEqual([
      {
        enabled: true,
        folder: '/media/erfunden',
        interval: 'weekly',
        keep: 3,
        passphrase: PASSPHRASE,
      },
    ])
  })

  it('keep a stored passphrase when none is typed', async () => {
    const server = fakeServer({
      [READ]: () => ({ body: automaticBackup(ON) }),
      [SAVE]: () => ({ body: automaticBackup(ON) }),
    })
    render(<AutomaticBackup />)

    const settings = await form()
    expect(
      settings.getByText(/Leer lassen, um sie zu behalten/),
    ).toBeInTheDocument()
    fireEvent.click(settings.getByRole('button', { name: 'Speichern' }))

    await screen.findByText(/Letzte Sicherung/)
    expect(server.sent(SAVE)).toEqual([
      { enabled: true, folder: '/media/erfunden', interval: 'daily', keep: 7 },
    ])
  })

  it('check the passphrase and the number before saving', async () => {
    const server = fakeServer()
    render(<AutomaticBackup />)

    const settings = await form()
    fireEvent.click(
      settings.getByRole('switch', { name: 'Automatisch sichern' }),
    )
    type(settings, 'Passphrase *', PASSPHRASE)
    type(settings, 'Passphrase wiederholen', 'something else entirely')
    fireEvent.click(settings.getByRole('button', { name: 'Speichern' }))
    expect(settings.getByText(/stimmen nicht überein/)).toBeInTheDocument()

    type(settings, 'Anzahl aufbewahrter Sicherungen', '0')
    fireEvent.click(settings.getByRole('button', { name: 'Speichern' }))
    expect(settings.getByText(/Anzahl von 1 bis 100/)).toBeInTheDocument()
    expect(server.sent(SAVE)).toEqual([])
  })

  it('report a refused folder', async () => {
    fakeServer({
      [SAVE]: () => ({
        status: 409,
        body: { detail: 'backup_folder_missing' },
      }),
    })
    render(<AutomaticBackup />)

    const settings = await form()
    fireEvent.click(
      settings.getByRole('switch', { name: 'Automatisch sichern' }),
    )
    type(settings, 'Ordner', '/media/erfunden')
    type(settings, 'Passphrase *', PASSPHRASE)
    type(settings, 'Passphrase wiederholen', PASSPHRASE)
    fireEvent.click(settings.getByRole('button', { name: 'Speichern' }))

    expect(
      await settings.findByText(/Den Ordner gibt es nicht/),
    ).toBeInTheDocument()
  })

  it('warn about a failed run, a stale backup, and the same disk', async () => {
    fakeServer({
      [READ]: () => ({
        body: automaticBackup({
          ...ON,
          last_problem: 'backup_folder_not_writable',
          last_attempt_at: '2026-07-07T08:30:00+00:00',
          stale: true,
          same_filesystem: true,
        }),
      }),
    })
    render(<AutomaticBackup />)

    expect(
      await screen.findByText(
        `Der letzte Versuch am ${formatDateTime('2026-07-07T08:30:00+00:00')} ist gescheitert: In den Ordner darf die App nicht schreiben.`,
      ),
    ).toBeInTheDocument()
    expect(screen.getByText(/derselben Festplatte/)).toBeInTheDocument()
  })

  it('warn when there is no current backup', async () => {
    fakeServer({
      [READ]: () => ({ body: automaticBackup({ enabled: true, stale: true }) }),
    })
    render(<AutomaticBackup />)

    expect(
      await screen.findByText(/noch keine automatische/),
    ).toBeInTheDocument()
    expect(screen.getByText(/mehr als zwei Intervallen/)).toBeInTheDocument()
  })

  it('write a backup on request and show the result', async () => {
    let ran = false
    const server = fakeServer({
      [READ]: () => ({
        body: automaticBackup(
          ran ? ON : { enabled: true, passphrase_stored: true },
        ),
      }),
      [RUN]: () => {
        ran = true
        return { body: automaticBackup(ON) }
      },
    })
    render(<AutomaticBackup />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Jetzt sichern' }),
    )

    expect(await screen.findByText(/Letzte Sicherung/)).toBeInTheDocument()
    expect(server.sent(RUN)).toHaveLength(1)
  })

  it('refuse an answer of the wrong shape', async () => {
    fakeServer({
      [READ]: () => ({
        body: automaticBackup({ ...ON, last_backup_file: '../elsewhere' }),
      }),
    })
    render(<AutomaticBackup />)

    expect(
      await screen.findByText(/konnte nicht geladen werden/),
    ).toBeInTheDocument()
  })
})
