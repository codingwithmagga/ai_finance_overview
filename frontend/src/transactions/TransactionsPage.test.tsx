import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import {
  detail,
  documentLink,
  documentLinks,
  found,
  item,
  receiptSuggestion,
  suggestions,
} from '../test/data'
import { fakeServer } from '../test/server'
import TransactionsPage from './TransactionsPage'

const SEARCH = 'POST /api/transactions/search'

async function apply(fields: Record<string, string>) {
  for (const [label, value] of Object.entries(fields)) {
    fireEvent.change(await screen.findByLabelText(label), {
      target: { value },
    })
  }
  fireEvent.click(screen.getByRole('button', { name: 'Anwenden' }))
}

describe('transaction list', () => {
  it('shows transactions with signed amounts and the first purpose line', async () => {
    fakeServer()
    render(<TransactionsPage />)

    const row = await screen.findByRole('row', { name: /Buchladen/ })
    expect(row).toHaveTextContent(
      /04\.01\.2026.*Girokonto \(Test\).*Kartenzahlung.*-19,90/,
    )
    expect(row).not.toHaveTextContent('Bestellung 17')
  })

  it('names trades by kind and quantity and says that they are left out of the totals', async () => {
    fakeServer({
      [SEARCH]: () => ({
        body: found({
          items: [
            item({
              id: 21,
              counterparty_name: 'Invented World ETF',
              kind: 'buy',
              symbol: 'ZZ00INVENT01',
              security_name: 'Invented World ETF',
              quantity: '1.5',
              price: '100',
              amount_minor: -15000,
            }),
          ],
          totals: [],
          asset_movement_count: 1,
        }),
      }),
    })
    render(<TransactionsPage />)

    const row = await screen.findByRole('row', { name: /Invented World ETF/ })
    expect(row).toHaveTextContent('Kauf · 1,5 Stück')
    expect(row).toHaveTextContent('-150,00')
    expect(
      screen.getByText(
        '1 Käufe, Verkäufe, Ein- und Auszahlungen sowie Ein- und Ausbuchungen sind nicht eingerechnet.',
      ),
    ).toBeInTheDocument()
  })

  it('shows the original amount of a purchase abroad, but not of a domestic one', async () => {
    const abroad = {
      amount_minor: -9174,
      original_amount_minor: -10000,
      original_currency: 'USD',
      original_currency_exponent: 2,
    }
    fakeServer({
      [SEARCH]: () => ({
        body: found({
          items: [
            item({ id: 11, ...abroad }),
            item({
              id: 12,
              counterparty_name: 'Bäckerei Körnchen',
              original_amount_minor: -420,
              original_currency: 'EUR',
              original_currency_exponent: 2,
            }),
          ],
        }),
      }),
    })
    render(<TransactionsPage />)

    const foreign = await screen.findByRole('row', { name: /Buchladen/ })
    expect(foreign).toHaveTextContent(/-91,74.*ursprünglich -100,00.*\$/)
    const domestic = screen.getByRole('row', { name: /Bäckerei/ })
    expect(domestic).not.toHaveTextContent('ursprünglich')
  })

  it('shows totals per currency and says that pending ones are left out', async () => {
    fakeServer({
      [SEARCH]: () => ({
        body: found({
          pending_count: 2,
          totals: [
            {
              currency: 'EUR',
              currency_exponent: 2,
              income_minor: 100000,
              expense_minor: -2500,
              booked_count: 4,
            },
            {
              currency: 'USD',
              currency_exponent: 2,
              income_minor: 0,
              expense_minor: -1000,
              booked_count: 1,
            },
          ],
        }),
      }),
    })
    render(<TransactionsPage />)

    const table = await screen.findByRole('table', {
      name: 'Summen der gefundenen Umsätze',
    })
    expect(within(table).getByRole('row', { name: /EUR/ })).toHaveTextContent(
      /1\.000,00.*-25,00/,
    )
    expect(within(table).getByRole('row', { name: /USD/ })).toHaveTextContent(
      /-10,00/,
    )
    expect(
      screen.getByText(/Vorgemerkte Umsätze unter den Treffern: 2/),
    ).toBeInTheDocument()
  })

  it('marks pending entries by text and shows a missing booking date', async () => {
    fakeServer({
      [SEARCH]: () => ({
        body: found({
          items: [item({ status: 'pending', booking_date: null })],
        }),
      }),
    })
    render(<TransactionsPage />)

    const row = await screen.findByRole('row', { name: /Buchladen/ })
    expect(row).toHaveTextContent(/noch ohne Buchungsdatum/)
    expect(row).toHaveTextContent('Vorgemerkt')
  })

  it('sends the combined filters in the body, never in the URL', async () => {
    const server = fakeServer()
    render(<TransactionsPage />)

    await apply({
      Suche: ' Müller & 100% ',
      'Betrag ab': '12,50',
      Währung: 'eur',
      'Gebucht ab': '2026-01-01',
    })
    fireEvent.change(screen.getByLabelText('Art'), {
      target: { value: 'expense' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Anwenden' }))

    await screen.findByRole('row', { name: /Buchladen/ })
    const sent = server.sent(SEARCH)
    expect(sent.at(-1)).toMatchObject({
      text: 'Müller & 100%',
      min_amount: '12.50',
      currency: 'EUR',
      booked_from: '2026-01-01',
      direction: 'expense',
      page: 1,
    })
    expect(server.calls.every((c) => !c.path.includes('M%C3%BCller'))).toBe(
      true,
    )
    expect(server.calls.every((c) => !c.path.includes('?'))).toBe(true)
  })

  it('does not search with invalid filters', async () => {
    const server = fakeServer()
    render(<TransactionsPage />)
    await screen.findByRole('row', { name: /Buchladen/ })

    fireEvent.change(screen.getByLabelText('Betrag ab'), {
      target: { value: 'abc' },
    })

    expect(screen.getByText('Zahl wie 12,50 eingeben.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Anwenden' })).toBeDisabled()
    fireEvent.change(screen.getByLabelText('Betrag ab'), {
      target: { value: '5' },
    })
    expect(
      screen.getByText('Für Beträge eine Währung wie EUR angeben.'),
    ).toBeInTheDocument()
    expect(server.sent(SEARCH)).toHaveLength(1)
  })

  it('says so when nothing is found', async () => {
    fakeServer({
      [SEARCH]: () => ({
        body: found({ items: [], matching_count: 0, totals: [] }),
      }),
    })
    render(<TransactionsPage />)

    expect(
      await screen.findByText('Keine Umsätze gefunden.'),
    ).toBeInTheDocument()
    await apply({ Suche: 'xyz' })
    expect(
      await screen.findByText('Keine Umsätze für diese Suche und Filter.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Keine gebuchten Umsätze, daher keine Summen.'),
    ).toBeInTheDocument()
  })

  it('pages through the results and stops at the boundaries', async () => {
    const server = fakeServer({
      [SEARCH]: () => ({ body: found({ matching_count: 120 }) }),
    })
    render(<TransactionsPage />)

    expect(await screen.findByText('Seite 1 von 3')).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Vorherige Seite' }),
    ).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: 'Nächste Seite' }))
    expect(await screen.findByText('Seite 2 von 3')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Letzte Seite' }))

    expect(await screen.findByText('Seite 3 von 3')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Nächste Seite' })).toBeDisabled()
    fireEvent.click(screen.getByRole('button', { name: 'Erste Seite' }))
    expect(await screen.findByText('Seite 1 von 3')).toBeInTheDocument()
    expect(server.sent(SEARCH).map((b) => b.page)).toEqual([1, 2, 3, 1])
  })

  it('jumps to a typed page', async () => {
    const server = fakeServer({
      [SEARCH]: () => ({ body: found({ matching_count: 500 }) }),
    })
    render(<TransactionsPage />)

    fireEvent.change(await screen.findByLabelText('Gehe zu Seite'), {
      target: { value: '8' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Los' }))

    expect(await screen.findByText('Seite 8 von 10')).toBeInTheDocument()
    expect(server.sent(SEARCH).at(-1)?.page).toBe(8)
  })

  it('asks for another page size and starts again on the first page', async () => {
    const server = fakeServer({
      [SEARCH]: () => ({ body: found({ matching_count: 120 }) }),
    })
    render(<TransactionsPage />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Nächste Seite' }),
    )
    expect(await screen.findByText('Seite 2 von 3')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Einträge pro Seite'), {
      target: { value: '25' },
    })

    expect(await screen.findByText('Seite 1 von 5')).toBeInTheDocument()
    const last = server.sent(SEARCH).at(-1)
    expect(last?.page_size).toBe(25)
    expect(last?.page).toBe(1)
  })

  it('remembers the chosen page size after leaving the list', async () => {
    const server = fakeServer({
      [SEARCH]: () => ({ body: found({ matching_count: 120 }) }),
    })
    const first = render(<TransactionsPage />)
    fireEvent.change(await screen.findByLabelText('Einträge pro Seite'), {
      target: { value: '25' },
    })
    expect(await screen.findByText('Seite 1 von 5')).toBeInTheDocument()
    first.unmount()

    render(<TransactionsPage />)

    expect(await screen.findByText('Seite 1 von 5')).toBeInTheDocument()
    expect(screen.getByLabelText('Einträge pro Seite')).toHaveValue('25')
    expect(server.sent(SEARCH).at(-1)?.page_size).toBe(25)
  })

  it('sorts by a column and reverses on a second click', async () => {
    const server = fakeServer()
    render(<TransactionsPage />)

    fireEvent.click(await screen.findByRole('button', { name: 'Betrag' }))
    await screen.findByRole('row', { name: /Buchladen/ })
    fireEvent.click(screen.getByRole('button', { name: 'Betrag' }))
    await screen.findByRole('row', { name: /Buchladen/ })

    expect(server.sent(SEARCH).slice(1)).toMatchObject([
      { sort: 'amount', order: 'descending' },
      { sort: 'amount', order: 'ascending' },
    ])
  })

  it('reports a failed search', async () => {
    fakeServer({ [SEARCH]: () => 'offline' })
    render(<TransactionsPage />)

    expect(
      await screen.findByText('Umsätze konnten nicht geladen werden'),
    ).toBeInTheDocument()
  })

  it('rejects an answer of the wrong shape', async () => {
    fakeServer({ [SEARCH]: () => ({ body: { items: [{ id: 'x' }] } }) })
    render(<TransactionsPage />)

    expect(await screen.findByText(/unerwartete Antwort/)).toBeInTheDocument()
  })
})

describe('transaction details', () => {
  const GET = 'GET /api/transactions/11'
  const PUT = 'PUT /api/transactions/11/note'

  async function open() {
    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Details zu Buchladen Eselsohr',
      }),
    )
    return within(await screen.findByRole('dialog'))
  }

  it('show every purpose line, the references, and the import origin', async () => {
    fakeServer({ [GET]: () => ({ body: detail() }) })
    render(<TransactionsPage />)
    const dialog = await open()

    expect(await dialog.findByText('Bestellung 17')).toBeInTheDocument()
    expect(dialog.getByText('Kartenzahlung')).toBeInTheDocument()
    expect(dialog.getByText('E2E-1')).toBeInTheDocument()
    expect(dialog.getByText('DE00000000000000000042')).toBeInTheDocument()
    expect(
      dialog.getByText(/erfunden\.xml \(camt\.052\), importiert am/),
    ).toBeInTheDocument()
  })

  it('show the purchase date and the original amount of a card purchase', async () => {
    fakeServer({
      [GET]: () => ({
        body: detail({
          purchase_date: '2026-01-02',
          original_amount_minor: -10000,
          original_currency: 'USD',
          original_currency_exponent: 2,
        }),
      }),
    })
    render(<TransactionsPage />)
    const dialog = await open()

    expect(await dialog.findByText('02.01.2026')).toBeInTheDocument()
    expect(dialog.getByText(/-100,00/)).toBeInTheDocument()
  })

  it('show the security, ISIN, quantity, and price of a trade', async () => {
    fakeServer({
      [GET]: () => ({
        body: detail({
          kind: 'sell',
          symbol: 'ZZ00INVENT01',
          security_name: 'Invented World ETF',
          quantity: '-0.5',
          price: '120.5',
        }),
      }),
    })
    render(<TransactionsPage />)
    const dialog = await open()

    expect(await dialog.findByText('Verkauf')).toBeInTheDocument()
    expect(dialog.getByText('ZZ00INVENT01')).toBeInTheDocument()
    expect(dialog.getByText('Invented World ETF')).toBeInTheDocument()
    expect(dialog.getByText('-0,5')).toBeInTheDocument()
    expect(dialog.getByText(/120,5\s€|120,5 EUR/)).toBeInTheDocument()
  })

  it('show the documents linked to the transaction', async () => {
    fakeServer({
      [GET]: () => ({ body: detail() }),
      'GET /api/document-links?transaction_id=11': () => ({
        body: documentLinks([documentLink()]),
      }),
    })
    render(<TransactionsPage />)
    const dialog = await open()

    expect(await dialog.findByText('Erfundener Beleg')).toBeInTheDocument()
    expect(
      dialog.getByRole('link', { name: 'Erfundener Beleg in Paperless öffnen' }),
    ).toBeInTheDocument()
  })

  it('link a suggested receipt, which then shows as a document', async () => {
    let linked = false
    fakeServer({
      [GET]: () => ({ body: detail() }),
      'GET /api/document-links?transaction_id=11': () => ({
        body: documentLinks(
          linked ? [documentLink({ title: 'Erfundene Rechnung' })] : [],
        ),
      }),
      'GET /api/transactions/11/document-suggestions': () => ({
        body: suggestions(linked ? [] : [receiptSuggestion()]),
      }),
      'POST /api/document-links': () => {
        linked = true
        return { status: 201, body: documentLink() }
      },
    })
    render(<TransactionsPage />)
    const dialog = await open()

    fireEvent.click(
      await dialog.findByRole('button', {
        name: 'Erfundene Rechnung als Beleg verknüpfen',
      }),
    )

    const documents = await dialog.findByRole('region', { name: 'Dokumente' })
    expect(
      await within(documents).findByText('Erfundene Rechnung'),
    ).toBeInTheDocument()
    expect(
      await dialog.findByText(/kein passendes Dokument/),
    ).toBeInTheDocument()
  })

  it('save a note, which then shows in the list', async () => {
    let note: string | null = null
    const server = fakeServer({
      [GET]: () => ({ body: detail() }),
      [PUT]: ({ body }) => {
        note = body.note as string
        return { body: detail({ note }) }
      },
      [SEARCH]: () => ({ body: found({ items: [item({ note })] }) }),
    })
    render(<TransactionsPage />)
    const dialog = await open()

    const save = await dialog.findByRole('button', { name: 'Notiz speichern' })
    expect(save).toBeDisabled()
    fireEvent.change(dialog.getByLabelText('Notiz'), {
      target: { value: 'Geschenk' },
    })
    fireEvent.click(save)

    expect(await dialog.findByText('Notiz gespeichert.')).toBeInTheDocument()
    expect(server.sent(PUT)).toEqual([{ note: 'Geschenk' }])
    fireEvent.click(dialog.getByRole('button', { name: 'Schließen' }))
    expect(await screen.findByText('Mit Notiz')).toBeInTheDocument()
  })

  const COST = 'PUT /api/transactions/11/cost'
  const arrived = { kind: 'transfer_in', quantity: '10', amount_minor: 0 }

  it('save the cost of securities that were transferred in', async () => {
    const server = fakeServer({
      [GET]: () => ({ body: detail(arrived) }),
      [COST]: () => ({ body: detail({ ...arrived, cost_minor: 123450 }) }),
    })
    render(<TransactionsPage />)
    const dialog = await open()

    expect(await dialog.findByText('Einbuchung')).toBeInTheDocument()
    const field = dialog.getByLabelText('Kaufpreis gesamt in EUR')
    const save = dialog.getByRole('button', { name: 'Kaufpreis speichern' })
    expect(save).toBeDisabled()
    fireEvent.change(field, { target: { value: '12.34' } })
    expect(dialog.getByText(/Gib einen Betrag wie/)).toBeInTheDocument()
    expect(save).toBeDisabled()
    fireEvent.change(field, { target: { value: '1.234,50' } })
    fireEvent.click(save)

    expect(await dialog.findByText('Kaufpreis gespeichert.')).toBeInTheDocument()
    expect(server.sent(COST)).toEqual([{ cost: '1234.50' }])
    expect(field).toHaveValue('1234,50')
  })

  it('remove a cost again', async () => {
    const server = fakeServer({
      [GET]: () => ({ body: detail({ ...arrived, cost_minor: 0 }) }),
      [COST]: () => ({ body: detail(arrived) }),
    })
    render(<TransactionsPage />)
    const dialog = await open()

    const field = await dialog.findByLabelText('Kaufpreis gesamt in EUR')
    expect(field).toHaveValue('0,00')
    fireEvent.change(field, { target: { value: '' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Kaufpreis speichern' }))

    expect(await dialog.findByText('Kaufpreis gespeichert.')).toBeInTheDocument()
    expect(server.sent(COST)).toEqual([{ cost: null }])
  })

  it('ask for no cost of a purchase', async () => {
    fakeServer({ [GET]: () => ({ body: detail({ kind: 'buy', quantity: '1' }) }) })
    render(<TransactionsPage />)
    const dialog = await open()

    expect(await dialog.findByText('Kauf')).toBeInTheDocument()
    expect(dialog.queryByLabelText(/Kaufpreis/)).not.toBeInTheDocument()
  })

  it('report a note that could not be saved', async () => {
    fakeServer({
      [GET]: () => ({ body: detail() }),
      [PUT]: () => ({ status: 404, body: { detail: 'transaction_not_found' } }),
    })
    render(<TransactionsPage />)
    const dialog = await open()

    fireEvent.change(await dialog.findByLabelText('Notiz'), {
      target: { value: 'x' },
    })
    fireEvent.click(dialog.getByRole('button', { name: 'Notiz speichern' }))

    expect(
      await dialog.findByText('Notiz konnte nicht gespeichert werden'),
    ).toBeInTheDocument()
    expect(dialog.getByText(/gibt es nicht mehr/)).toBeInTheDocument()
  })
})
