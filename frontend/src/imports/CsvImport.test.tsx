import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { preview } from '../test/data'
import { card, choose, file } from '../test/files'
import { fakeServer } from '../test/server'
import ImportPage from './ImportPage'

const PREVIEW = 'POST /api/imports/preview'
const CONFIRM = 'POST /api/imports'
const INSPECT = 'POST /api/csv/inspect'
const PROFILES = 'GET /api/csv/profiles'
const SAVE = 'POST /api/csv/profiles'

const HEADER = ['Buchungstag', 'Empfänger', 'Zweck', 'Betrag']
const bank = { id: 5, name: 'Beispielbank' }

const inspection = {
  encoding: 'utf-8',
  delimiter: ';',
  sheets: [],
  sheet: null,
  rows: [
    { line: 1, fields: ['Umsätze'] },
    { line: 3, fields: HEADER },
    { line: 4, fields: ['04.01.2026', 'Buchladen', 'Karte', '-19,90'] },
  ],
}

const needsProfile = ({ body }: { body: Record<string, unknown> }) =>
  body.profile_id
    ? { body: preview({ profile_id: body.profile_id }) }
    : { status: 409, body: { detail: 'profile_required' } }

// By label: searching a large dialog by role is slow in jsdom.
function pick(scope: HTMLElement, label: string, value: string) {
  const field = within(scope).getByLabelText(label, { selector: 'select' })
  fireEvent.change(field, { target: { value } })
}

async function openMapping(name = 'giro.csv') {
  const region = await card(name)
  fireEvent.click(
    await within(region).findByRole('button', { name: 'Spalten zuordnen' }),
  )
  const dialog = await screen.findByRole('dialog')
  await within(dialog).findByRole('table', { name: 'Anfang der Datei' })
  return dialog
}

/** Chooses the header row and the columns that every profile needs. */
function map(dialog: HTMLElement) {
  pick(dialog, 'Zeile mit den Spaltennamen', '3')
  fireEvent.change(within(dialog).getByLabelText(/Name des Profils/), {
    target: { value: 'Beispielbank' },
  })
  pick(dialog, 'Buchungstag', 'Buchungstag')
  pick(dialog, 'Betrag', 'Betrag')
}

function save(dialog: HTMLElement) {
  return within(dialog).getByText('Profil speichern', { selector: 'button' })
}

describe('a CSV file', () => {
  it('is dropped and chosen like any other', () => {
    fakeServer()
    render(<ImportPage />)

    expect(screen.getByLabelText('Kontoauszugsdateien')).toHaveAttribute(
      'accept',
      '.xml,.zip,.csv,.xlsx',
    )
  })

  it('names the profile that its header matched, and confirms it', async () => {
    const server = fakeServer({
      [PROFILES]: () => ({ body: [bank] }),
      [PREVIEW]: () => ({ body: preview({ profile_id: 5 }) }),
    })
    render(<ImportPage />)
    choose(file('giro.csv'))
    const region = within(await card('giro.csv'))

    expect(await region.findByText(/CSV-Profil:/)).toHaveTextContent(
      'Beispielbank',
    )
    fireEvent.click(region.getByRole('button', { name: 'Import bestätigen' }))

    await region.findByText(/Importiert/)
    expect(server.sent(CONFIRM)[0]).toMatchObject({ profile_id: 5 })
  })

  it('lets the user choose between several matching profiles', async () => {
    const server = fakeServer({
      [PROFILES]: () => ({ body: [bank, { id: 6, name: 'Andere Bank' }] }),
      [PREVIEW]: ({ body }) =>
        body.profile_id
          ? { body: preview({ profile_id: body.profile_id }) }
          : { status: 409, body: { detail: 'several_profiles' } },
    })
    render(<ImportPage />)
    choose(file('giro.csv'))
    const region = await card('giro.csv')

    expect(await within(region).findByRole('alert')).toHaveTextContent(
      /Mehrere.*Wähle/,
    )
    await within(region).findByRole('option', { name: 'Andere Bank' })
    pick(region, 'CSV-Profil', '6')

    await within(region).findByRole('button', { name: 'Import bestätigen' })
    expect(server.sent(PREVIEW).at(-1)).toMatchObject({ profile_id: 6 })
  })

  it('is imported as a whole month if the user names it', async () => {
    const server = fakeServer({
      [PROFILES]: () => ({ body: [bank] }),
      [PREVIEW]: () => ({
        body: preview({ profile_id: 5, months: ['2026-04', '2026-05'] }),
      }),
    })
    render(<ImportPage />)
    choose(file('karte.xlsx'))
    const region = await card('karte.xlsx')
    const confirm = await within(region).findByRole('button', {
      name: 'Import bestätigen',
    })

    expect(within(region).getByLabelText('Monat der Datei')).toHaveValue('')
    pick(region, 'Monat der Datei', '2026-04')
    fireEvent.click(confirm)

    await within(region).findByText(/Importiert/)
    expect(server.sent(CONFIRM)[0]).toMatchObject({ month: '2026-04' })
  })

  it('names no month unless the user chooses one', async () => {
    const server = fakeServer({
      [PROFILES]: () => ({ body: [bank] }),
      [PREVIEW]: () => ({
        body: preview({ profile_id: 5, months: ['2026-04'] }),
      }),
    })
    render(<ImportPage />)
    choose(file('karte.xlsx'))
    const region = within(await card('karte.xlsx'))
    fireEvent.click(
      await region.findByRole('button', { name: 'Import bestätigen' }),
    )

    await region.findByText(/Importiert/)
    expect(server.sent(CONFIRM)[0]).not.toHaveProperty('month')
  })

  it('offers no month where the server names none', async () => {
    fakeServer()
    render(<ImportPage />)
    choose(file('giro.xml'))
    const region = within(await card('giro.xml'))
    await region.findByRole('button', { name: 'Import bestätigen' })

    expect(region.queryByLabelText('Monat der Datei')).toBeNull()
  })

  it('offers no profiles for other files', async () => {
    fakeServer()
    render(<ImportPage />)
    choose(file('giro.xml'))
    const region = within(await card('giro.xml'))

    await region.findByRole('button', { name: 'Import bestätigen' })

    expect(region.queryByRole('combobox', { name: 'CSV-Profil' })).toBeNull()
  })

  it('shows where a row cannot be read', async () => {
    fakeServer({
      [PREVIEW]: () => ({
        status: 422,
        body: {
          detail: {
            code: 'invalid_file',
            problem: 'invalid_amount',
            location: {
              file: null,
              line: 7,
              column: 4,
              entry: null,
              element: null,
            },
          },
        },
      }),
    })
    render(<ImportPage />)
    choose(file('giro.csv'))
    const region = within(await card('giro.csv'))

    expect(await region.findByRole('alert')).toHaveTextContent(
      /Betrag.*Zeile 7, Spalte 4/,
    )
  })
})

// Filling in the large dialog takes several seconds in jsdom.
const SLOW = { timeout: 20_000 }

describe('mapping the columns of an unknown file', SLOW, () => {
  it('saves a profile and reads the file with it', async () => {
    let saved: unknown[] = []
    const server = fakeServer({
      [PROFILES]: () => ({ body: saved }),
      [PREVIEW]: needsProfile,
      [INSPECT]: () => ({ body: inspection }),
      [SAVE]: () => {
        saved = [bank]
        return { status: 201, body: bank }
      },
    })
    render(<ImportPage />)
    choose(file('giro.csv', 'a;b'))
    const dialog = await openMapping()

    expect(save(dialog)).toBeDisabled()
    map(dialog)
    pick(dialog, 'Gegenpartei', 'Empfänger')
    fireEvent.click(
      within(dialog).getByLabelText('Zweck', { selector: 'input' }),
    )
    fireEvent.click(save(dialog))

    const region = within(await card('giro.csv'))
    await region.findByRole('button', { name: 'Import bestätigen' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(server.sent(SAVE)[0]).toEqual({
      name: 'Beispielbank',
      content: btoa('a;b'),
      profile: {
        sheet: null,
        encoding: 'utf-8',
        delimiter: ';',
        header: HEADER,
        date_format: 'DD.MM.YYYY',
        decimal_separator: ',',
        columns: {
          booking_date: 'Buchungstag',
          value_date: null,
          counterparty_name: 'Empfänger',
          counterparty_iban: null,
          purpose: ['Zweck'],
          end_to_end_reference: null,
          mandate_reference: null,
          creditor_id: null,
          bank_reference: null,
          account_iban: null,
          purchase_date: null,
          original_amount: null,
          original_currency: null,
        },
        amount: {
          kind: 'signed',
          column: 'Betrag',
          positive_is_outgoing: false,
        },
        currency: { code: 'EUR' },
        status: null,
        ends_at_blank_row: false,
      },
    })
    expect(server.sent(PREVIEW).at(-1)).toMatchObject({ profile_id: 5 })
  })

  it('needs both columns of a split amount and distinct statuses', async () => {
    const server = fakeServer({
      [PREVIEW]: needsProfile,
      [INSPECT]: () => ({ body: inspection }),
      [SAVE]: () => ({ status: 201, body: bank }),
    })
    render(<ImportPage />)
    choose(file('giro.csv'))
    const dialog = await openMapping()
    map(dialog)

    pick(dialog, 'Aufbau der Beträge', 'split')
    pick(dialog, 'Spalte für Ausgänge', 'Betrag')
    expect(save(dialog)).toBeDisabled()
    pick(dialog, 'Spalte für Eingänge', 'Zweck')
    expect(save(dialog)).toBeEnabled()

    pick(dialog, 'Spalte für den Status', 'Empfänger')
    expect(save(dialog)).toBeDisabled()
    fireEvent.change(within(dialog).getByLabelText('Wert für vorgemerkt'), {
      target: { value: 'offen' },
    })
    fireEvent.click(save(dialog))

    await vi.waitFor(() => expect(server.sent(SAVE)).toHaveLength(1))
    expect(server.sent(SAVE)[0]?.profile).toMatchObject({
      amount: { kind: 'split', debit: 'Betrag', credit: 'Zweck' },
      status: { column: 'Empfänger', booked: '', pending: 'offen' },
    })
  })

  it('reads pending rows from the booking date', async () => {
    const server = fakeServer({
      [PREVIEW]: needsProfile,
      [INSPECT]: () => ({ body: inspection }),
      [SAVE]: () => ({ status: 201, body: bank }),
    })
    render(<ImportPage />)
    choose(file('giro.csv'))
    const dialog = await openMapping()
    map(dialog)

    pick(dialog, 'Spalte für den Status', 'Buchungstag')
    expect(
      within(dialog).queryByLabelText('Wert für gebucht (darf leer sein)'),
    ).toBeNull()
    fireEvent.change(within(dialog).getByLabelText('Wert für vorgemerkt'), {
      target: { value: 'offen' },
    })
    fireEvent.click(
      within(dialog).getByLabelText(/Tabelle endet an der ersten leeren Zeile/),
    )
    fireEvent.click(save(dialog))

    await vi.waitFor(() => expect(server.sent(SAVE)).toHaveLength(1))
    expect(server.sent(SAVE)[0]?.profile).toMatchObject({
      status: { column: 'Buchungstag', booked: null, pending: 'offen' },
      ends_at_blank_row: true,
    })
  })

  it('reads the file again with other settings', async () => {
    const server = fakeServer({
      [PREVIEW]: needsProfile,
      [INSPECT]: ({ body }) => ({
        body: { ...inspection, delimiter: body.delimiter ?? ';' },
      }),
    })
    render(<ImportPage />)
    choose(file('giro.csv', 'a;b'))
    const dialog = await openMapping()
    map(dialog)

    pick(dialog, 'Trennzeichen', ',')

    await vi.waitFor(() =>
      expect(server.sent(INSPECT).at(-1)).toEqual({
        content: btoa('a;b'),
        encoding: 'utf-8',
        delimiter: ',',
      }),
    )
    // Columns of another reading would no longer fit.
    await within(dialog).findByRole('table', { name: 'Anfang der Datei' })
    expect(save(dialog)).toBeDisabled()
  })

  it('keeps the dialog open and says where the file does not fit', async () => {
    fakeServer({
      [PREVIEW]: needsProfile,
      [INSPECT]: () => ({ body: inspection }),
      [SAVE]: () => ({
        status: 422,
        body: {
          detail: {
            code: 'invalid_file',
            problem: 'invalid_date',
            location: {
              file: null,
              line: 4,
              column: 1,
              entry: null,
              element: null,
            },
          },
        },
      }),
    })
    render(<ImportPage />)
    choose(file('giro.csv'))
    const dialog = await openMapping()
    map(dialog)

    fireEvent.click(save(dialog))

    expect(await within(dialog).findByRole('alert')).toHaveTextContent(
      /Datum.*Zeile 4, Spalte 1/,
    )
    expect(save(dialog)).toBeEnabled()
  })

  it('offers another encoding if the suggested one fails', async () => {
    const server = fakeServer({
      [PREVIEW]: needsProfile,
      [INSPECT]: ({ body }) =>
        body.encoding === 'windows-1252'
          ? { body: { ...inspection, encoding: 'windows-1252' } }
          : {
              status: 422,
              body: {
                detail: {
                  code: 'invalid_file',
                  problem: 'invalid_encoding',
                  location: {
                    file: null,
                    line: 2,
                    column: null,
                    entry: null,
                    element: null,
                  },
                },
              },
            },
    })
    render(<ImportPage />)
    choose(file('giro.csv'))
    const region = await card('giro.csv')
    fireEvent.click(
      await within(region).findByRole('button', { name: 'Spalten zuordnen' }),
    )
    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByRole('alert')

    pick(dialog, 'Zeichensatz', 'windows-1252')

    await within(dialog).findByRole('table', { name: 'Anfang der Datei' })
    expect(server.sent(INSPECT)).toHaveLength(2)
  })
})

describe('saved profiles', () => {
  it('can be deleted after a confirmation', async () => {
    let saved = [bank]
    const server = fakeServer({
      [PROFILES]: () => ({ body: saved }),
      'DELETE /api/csv/profiles/5': () => {
        saved = []
        return { status: 204 }
      },
    })
    render(<ImportPage />)

    fireEvent.click(
      await screen.findByRole('button', {
        name: 'CSV-Profil Beispielbank löschen',
      }),
    )
    expect(server.calls.some((c) => c.method === 'DELETE')).toBe(false)
    const dialog = screen.getByRole('dialog')
    fireEvent.click(
      within(dialog).getByRole('button', { name: 'Profil löschen' }),
    )

    await vi.waitFor(() =>
      expect(screen.queryByText('Beispielbank')).toBeNull(),
    )
  })
})

describe('a spreadsheet', () => {
  const sheetInspection = {
    encoding: null,
    delimiter: null,
    sheets: ['Übersicht', 'transactions'],
    sheet: 'Übersicht',
    rows: inspection.rows,
  }

  it('is mapped by sheet, with the purchase date and the original amount', async () => {
    const server = fakeServer({
      [PREVIEW]: needsProfile,
      [INSPECT]: ({ body }) => ({
        body: { ...sheetInspection, sheet: body.sheet ?? 'Übersicht' },
      }),
      [SAVE]: () => ({ status: 201, body: bank }),
    })
    render(<ImportPage />)
    choose(file('karte.xlsx', 'a'))
    const dialog = await openMapping('karte.xlsx')
    expect(within(dialog).queryByLabelText('Zeichensatz')).toBeNull()
    expect(within(dialog).queryByLabelText('Trennzeichen')).toBeNull()

    pick(dialog, 'Tabellenblatt', 'transactions')
    await vi.waitFor(() =>
      expect(server.sent(INSPECT).at(-1)).toEqual({
        content: btoa('a'),
        sheet: 'transactions',
      }),
    )
    await within(dialog).findByRole('table', { name: 'Anfang der Datei' })
    map(dialog)
    pick(dialog, 'Kaufdatum', 'Buchungstag')
    // Only one of the two: the profile is incomplete.
    pick(dialog, 'Ursprünglicher Betrag (Kreditkarte, freiwillig)', 'Betrag')
    expect(save(dialog)).toBeDisabled()
    pick(dialog, 'Währung des ursprünglichen Betrags', 'Zweck')
    fireEvent.click(save(dialog))

    await vi.waitFor(() => expect(server.sent(SAVE)).toHaveLength(1))
    expect(server.sent(SAVE)[0]?.profile).toMatchObject({
      sheet: 'transactions',
      columns: {
        purchase_date: 'Buchungstag',
        original_amount: 'Betrag',
        original_currency: 'Zweck',
      },
    })
  }, 20_000)
})
