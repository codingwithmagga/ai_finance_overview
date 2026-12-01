import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { details, entry, imported, preview } from '../test/data'
import { card, choose, file } from '../test/files'
import { fakeServer } from '../test/server'
import ImportPage from './ImportPage'

const PREVIEW = 'POST /api/imports/preview'
const CONFIRM = 'POST /api/imports'

async function confirmButton(name: string) {
  const region = await card(name)
  return within(region).findByRole('button', { name: 'Import bestätigen' })
}

describe('several files', () => {
  it('previews and confirms them one after another on the same page', async () => {
    let stored = 0
    const server = fakeServer({
      [PREVIEW]: ({ body }) => ({
        body: preview({ token: `${body.file_name}-${stored}` }),
      }),
      [CONFIRM]: ({ body }) => {
        stored += 1
        return {
          status: 201,
          body: imported({ id: stored, source_name: body.file_name }),
        }
      },
    })
    render(<ImportPage />)

    choose(file('giro.xml'), file('karte.xml'))
    fireEvent.click(await confirmButton('giro.xml'))

    expect(
      await within(await card('giro.xml')).findByText(/Importiert/),
    ).toBeInTheDocument()
    // The other file is compared again with what is stored now.
    await vi.waitFor(() =>
      expect(server.sent(PREVIEW)).toHaveLength(3),
    )
    fireEvent.click(await confirmButton('karte.xml'))

    expect(
      await within(await card('karte.xml')).findByText(/Importiert/),
    ).toBeInTheDocument()
    expect(server.sent(CONFIRM).map((body) => body.token)).toEqual([
      'giro.xml-0',
      'karte.xml-1',
    ])
  })

  it('takes dropped files', async () => {
    fakeServer()
    render(<ImportPage />)

    fireEvent.drop(screen.getByTestId('drop-zone'), {
      dataTransfer: { files: [file('giro.xml')], types: ['Files'] },
    })

    expect(await card('giro.xml')).toBeInTheDocument()
  })

  it('keeps a file that misses the drop zone from replacing the page', () => {
    fakeServer()
    render(<ImportPage />)

    const handled = !fireEvent.drop(document.body, {
      dataTransfer: { files: [file('giro.xml')], types: ['Files'] },
    })

    expect(handled).toBe(true)
  })

  it('offers a button for the keyboard that opens the file choice', () => {
    fakeServer()
    render(<ImportPage />)
    const input = screen.getByLabelText<HTMLInputElement>('Kontoauszugsdateien')
    const open = vi.spyOn(input, 'click')

    const button = screen.getByRole('button', { name: 'Dateien auswählen' })
    button.focus()
    fireEvent.click(button)

    expect(button.tagName).toBe('BUTTON')
    expect(button).toHaveFocus()
    expect(open).toHaveBeenCalled()
  })
})

describe('preview', () => {
  it('sends the file as base64 and stores nothing', async () => {
    const server = fakeServer()
    render(<ImportPage />)

    choose(file('giro.xml', '<x/>'))
    await confirmButton('giro.xml')

    expect(server.sent(PREVIEW)).toEqual([
      { file_name: 'giro.xml', content: btoa('<x/>'), account_id: null },
    ])
    fireEvent.click(
      screen.getByRole('button', { name: 'Import von giro.xml abbrechen' }),
    )
    expect(screen.queryByRole('region', { name: 'giro.xml' })).toBeNull()
    expect(server.sent(CONFIRM)).toEqual([])
  })

  it('shows counts, details, balance check, and notices', async () => {
    fakeServer({
      [PREVIEW]: () => ({
        body: preview({
          counts: { new: 1, present: 1, uncertain: 0, pending: 1 },
          replaced_pending: 2,
          notices: [
            {
              code: 'batch_not_split',
              position: 0,
              file: 2,
              line: 14,
              entry: 3,
            },
          ],
          entries: [
            entry(0),
            entry(1, 'present', {
              transaction: details({ counterparty_name: 'Beispiel AG' }),
              match: { id: 4, transaction: details() },
            }),
            entry(2, 'pending', {
              transaction: details({
                booking_date: null,
                value_date: '2026-01-06',
                counterparty_name: 'Café Müßiggang',
                amount_minor: -2350,
              }),
            }),
          ],
        }),
      }),
    })
    render(<ImportPage />)
    choose(file('giro.xml'))
    const region = within(await card('giro.xml'))

    const added = within(
      await region.findByRole('table', { name: 'Neue Umsätze' }),
    )
    expect(added.getByRole('row', { name: /Buchladen/ })).toHaveTextContent(
      /04\.01\.2026.*Buchladen Eselsohr.*Kartenzahlung.*-19,90/,
    )
    expect(region.getByText('Girokonto (Test)')).toBeInTheDocument()
    expect(region.getByText(/Vorgemerkte.*ersetzt.*2/)).toBeInTheDocument()
    expect(region.getByText(/Salden stimmen/)).toBeInTheDocument()
    expect(region.getByText(/Datei 2.*Buchung 3.*Zeile 14/)).toBeInTheDocument()

    fireEvent.click(
      region.getByRole('button', { name: 'Bereits vorhanden (1)' }),
    )
    expect(
      await region.findByRole('table', { name: 'Bereits vorhandene Umsätze' }),
    ).toHaveTextContent('Beispiel AG')
    fireEvent.click(region.getByRole('button', { name: 'Vorgemerkt (1)' }))
    expect(
      await region.findByRole('table', { name: 'Vorgemerkte Umsätze' }),
    ).toHaveTextContent(/06\.01\.2026.*Café Müßiggang.*-23,50/)
  })

  it('blocks a file whose balances do not add up', async () => {
    fakeServer({
      [PREVIEW]: () => ({
        body: preview({
          balances: [
            {
              report: 1,
              status: 'mismatch',
              currency: 'EUR',
              currency_exponent: 2,
              difference_minor: 500,
            },
          ],
        }),
      }),
    })
    render(<ImportPage />)
    choose(file('giro.xml'))

    expect(await confirmButton('giro.xml')).toBeDisabled()
    expect(screen.getByRole('alert')).toHaveTextContent(
      /giro\.xml.*\+5,00.*Exportiere/,
    )
  })

  it('says when balances cannot be checked, and allows the import', async () => {
    fakeServer({
      [PREVIEW]: () => ({
        body: preview({
          balances: [
            {
              report: 1,
              status: 'not_verifiable',
              currency: null,
              currency_exponent: null,
              difference_minor: null,
            },
          ],
        }),
      }),
    })
    render(<ImportPage />)
    choose(file('giro.xml'))

    expect(await confirmButton('giro.xml')).toBeEnabled()
    expect(screen.getByText(/nicht geprüft werden/)).toBeInTheDocument()
  })

  it('offers no import if nothing would change', async () => {
    fakeServer({
      [PREVIEW]: () => ({ body: preview({ has_changes: false }) }),
    })
    render(<ImportPage />)
    choose(file('giro.xml'))

    expect(await confirmButton('giro.xml')).toBeDisabled()
    expect(screen.getByText(/nichts zu importieren/)).toBeInTheDocument()
  })
})

describe('account', () => {
  const unknownAccount = ({ body }: { body: Record<string, unknown> }) =>
    body.account_id === null
      ? { status: 409, body: { detail: 'account_required' } }
      : { body: preview({ account_id: body.account_id }) }

  it('is chosen when the file does not tell', async () => {
    const server = fakeServer({ [PREVIEW]: unknownAccount })
    render(<ImportPage />)
    choose(file('giro.xml'))
    const region = within(await card('giro.xml'))

    expect(await region.findByRole('alert')).toHaveTextContent(
      /giro\.xml.*Wähle/,
    )
    fireEvent.change(region.getByRole('combobox', { name: 'Konto' }), {
      target: { value: '2' },
    })
    fireEvent.click(await confirmButton('giro.xml'))

    await region.findByText(/Importiert/)
    expect(server.sent(CONFIRM)[0]).toMatchObject({ account_id: 2 })
  })

  it('can be created when there is none yet', async () => {
    const created = { id: 3, name: 'Neues Girokonto', type: 'checking' }
    let known: unknown[] = []
    const server = fakeServer({
      [PREVIEW]: unknownAccount,
      'GET /api/accounts': () => ({ body: known }),
      'POST /api/accounts': () => {
        known = [created]
        return { status: 201, body: created }
      },
    })
    render(<ImportPage />)
    choose(file('giro.xml'))
    const region = within(await card('giro.xml'))

    fireEvent.click(
      await region.findByRole('button', { name: 'Neues Konto anlegen' }),
    )
    const dialog = within(screen.getByRole('dialog'))
    fireEvent.change(dialog.getByRole('textbox', { name: /Name/ }), {
      target: { value: 'Neues Girokonto' },
    })
    fireEvent.click(dialog.getByRole('button', { name: 'Konto anlegen' }))

    await confirmButton('giro.xml')
    expect(server.sent('POST /api/accounts')).toEqual([
      { name: 'Neues Girokonto', type: 'checking' },
    ])
    expect(server.sent(PREVIEW).at(-1)).toMatchObject({ account_id: 3 })
  })

  it('can be changed after a mismatch', async () => {
    fakeServer({
      [PREVIEW]: ({ body }) =>
        body.account_id === 1
          ? { body: preview() }
          : body.account_id === 2
            ? { status: 409, body: { detail: 'account_mismatch' } }
            : { status: 409, body: { detail: 'account_required' } },
    })
    render(<ImportPage />)
    choose(file('giro.xml'))
    const region = within(await card('giro.xml'))
    const select = await region.findByRole('combobox', { name: 'Konto' })

    fireEvent.change(select, { target: { value: '2' } })
    expect(
      await region.findByText(/anderen Konto/),
    ).toBeInTheDocument()
    fireEvent.change(region.getByRole('combobox', { name: 'Konto' }), {
      target: { value: '1' },
    })

    expect(await confirmButton('giro.xml')).toBeEnabled()
  })
})

describe('uncertain matches', () => {
  const candidate = { id: 9, transaction: details({ purpose: 'Früher' }) }
  const uncertain = (candidates = [candidate]) =>
    preview({
      counts: { new: 0, present: 0, uncertain: 2, pending: 0 },
      entries: [
        entry(0, 'uncertain', { candidates }),
        entry(1, 'uncertain', { candidates }),
      ],
    })

  it('need a decision each before the import can be confirmed', async () => {
    const server = fakeServer({
      [PREVIEW]: () => ({ body: uncertain() }),
    })
    render(<ImportPage />)
    choose(file('giro.xml'))
    const button = await confirmButton('giro.xml')
    const group = (index: number) =>
      within(screen.getAllByRole('radiogroup')[index] as HTMLElement)

    expect(button).toBeDisabled()
    expect(screen.getByText(/Noch zu entscheiden: 2/)).toBeInTheDocument()
    fireEvent.click(group(0).getByRole('radio', { name: /Früher/ }))
    // One transaction cannot be two entries.
    expect(group(1).getByRole('radio', { name: /Früher/ })).toBeDisabled()
    expect(button).toBeDisabled()
    fireEvent.click(
      group(1).getByRole('radio', { name: 'Ist ein neuer Umsatz' }),
    )
    fireEvent.click(button)

    await screen.findByText(/Importiert/)
    expect(server.sent(CONFIRM)[0]).toMatchObject({
      decisions: [
        { position: 0, same_as: 9 },
        { position: 1, same_as: null },
      ],
    })
  })

  it('are asked again if their candidates change', async () => {
    let changed = false
    fakeServer({
      [PREVIEW]: () => ({
        body: changed
          ? uncertain([{ ...candidate, id: 10 }])
          : uncertain(),
      }),
      [CONFIRM]: () => {
        changed = true
        return { status: 409, body: { detail: 'preview_outdated' } }
      },
    })
    render(<ImportPage />)
    choose(file('giro.xml'))
    const button = await confirmButton('giro.xml')
    for (const group of screen.getAllByRole('radiogroup')) {
      fireEvent.click(
        within(group).getByRole('radio', { name: 'Ist ein neuer Umsatz' }),
      )
    }
    fireEvent.click(button)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /giro\.xml.*geändert.*erneut/,
    )
    expect(await screen.findByText(/Noch zu entscheiden: 2/)).toBeInTheDocument()
    expect(await confirmButton('giro.xml')).toBeDisabled()
  })
})

describe('errors', () => {
  it('names the file, the place, and the next step for unreadable files', async () => {
    fakeServer({
      [PREVIEW]: () => ({
        status: 422,
        body: {
          detail: {
            code: 'invalid_file',
            problem: 'unsupported_format',
            location: {
              file: null,
              line: 2,
              column: null,
              entry: null,
              element: null,
            },
          },
        },
      }),
    })
    render(<ImportPage />)
    choose(file('umsaetze.csv'))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /umsaetze\.csv.*camt\.052.*Zeile 2.*Exportiere/,
    )
    expect(
      screen.queryByRole('button', { name: 'Import bestätigen' }),
    ).toBeNull()
  })

  it.each([
    ['offline', 'offline' as const, /nicht erreichbar.*Starte/],
    ['an invalid answer', { body: { invented: true } }, /unerwartete Antwort/],
    ['a server error', { status: 500, body: {} }, /Fehler 500/],
  ])('reports %s and can try again', async (_, reply, message) => {
    let failing = true
    fakeServer({
      [PREVIEW]: () => (failing ? reply : { body: preview() }),
    })
    render(<ImportPage />)
    choose(file('giro.xml'))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('giro.xml')
    expect(alert).toHaveTextContent(message)
    failing = false
    fireEvent.click(screen.getByRole('button', { name: 'Erneut prüfen' }))

    expect(await confirmButton('giro.xml')).toBeEnabled()
  })

  it('offers no second try for a file that will not change', async () => {
    fakeServer({
      [PREVIEW]: () => ({
        status: 413,
        body: { detail: 'request_too_large' },
      }),
    })
    render(<ImportPage />)
    choose(file('giro.xml'))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /giro\.xml.*zu groß.*kürzeren Zeitraum/,
    )
    expect(
      screen.queryByRole('button', { name: 'Erneut prüfen' }),
    ).toBeNull()
  })

  it('refuses an empty file without sending it', async () => {
    const server = fakeServer()
    render(<ImportPage />)
    choose(file('leer.xml', ''))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /leer\.xml.*leer.*Exportiere/,
    )
    expect(server.sent(PREVIEW)).toEqual([])
  })

  it('says what to check if the answer to a confirmation is lost', async () => {
    fakeServer({ [CONFIRM]: () => 'offline' })
    render(<ImportPage />)
    choose(file('giro.xml'))
    fireEvent.click(await confirmButton('giro.xml'))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /giro\.xml.*Frühere Importe/,
    )
    expect(await confirmButton('giro.xml')).toBeEnabled()
  })
})
