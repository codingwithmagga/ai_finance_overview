import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { category, detail, item } from '../test/data'
import { fakeServer, type Reply } from '../test/server'
import MissingProofPage from './MissingProofPage'

const SEARCH = 'POST /api/missing-proof/search'
const OBLIGATIONS = 'GET /api/missing-proof/obligations'

afterEach(() => {
  vi.unstubAllGlobals()
})

const insurance = { ...category(1, 'Versicherungen'), needs_proof: true }

function result(items: unknown[] = [], minAmount = '50.00') {
  return { items, matching_count: items.length, min_amount: minAmount }
}

function obligations(changes: Record<string, unknown> = {}) {
  return { contracts: [], series: [], ...changes }
}

function insured(changes: Record<string, unknown> = {}) {
  return item({
    amount_minor: -12000,
    counterparty_name: 'Erfundene Versicherung',
    category: { category_id: 1, source: 'manual', rule_id: null },
    ...changes,
  })
}

function serve(routes: Record<string, () => Reply> = {}) {
  return fakeServer({
    'GET /api/categories': () => ({ body: [insurance] }),
    [SEARCH]: () => ({ body: result([insured()]) }),
    [OBLIGATIONS]: () => ({ body: obligations() }),
    ...routes,
  })
}

describe('missing proof', () => {
  it('lists expenses without proof, largest first by default', async () => {
    const server = serve()
    render(<MissingProofPage />)

    const table = await screen.findByRole('table', { name: 'Umsätze' })
    const row = within(table).getAllByRole('row')[1]
    expect(row).toHaveTextContent('Erfundene Versicherung')
    expect(row).toHaveTextContent('Versicherungen')
    expect(row).toHaveTextContent('-120,00')
    expect(screen.getByText('Ohne Beleg ab 50,00: 1')).toBeInTheDocument()
    expect(server.sent(SEARCH)[0]).toEqual({
      sort: 'amount',
      order: 'descending',
      page: 1,
      page_size: 50,
    })
  })

  it('remembers the chosen page size after leaving the list', async () => {
    const server = serve({
      [SEARCH]: () => ({
        body: { ...result([insured()]), matching_count: 120 },
      }),
    })
    const first = render(<MissingProofPage />)
    fireEvent.change(await screen.findByLabelText('Einträge pro Seite'), {
      target: { value: '100' },
    })
    expect(await screen.findByText('Seite 1 von 2')).toBeInTheDocument()
    first.unmount()

    render(<MissingProofPage />)

    expect(await screen.findByText('Seite 1 von 2')).toBeInTheDocument()
    expect(server.sent(SEARCH).at(-1)?.page_size).toBe(100)
  })

  it('says how to start while no category needs proof', async () => {
    serve({
      'GET /api/categories': () => ({ body: [category(1, 'Lebensmittel')] }),
      [SEARCH]: () => ({ body: result() }),
    })
    render(<MissingProofPage />)

    expect(
      await screen.findByText(/Noch keine Kategorie braucht einen Beleg/),
    ).toBeInTheDocument()
    expect(screen.getByText('Hier fehlt kein Beleg.')).toBeInTheDocument()
  })

  it('sends the filters in the body', async () => {
    const server = serve()
    render(<MissingProofPage />)
    await screen.findByRole('table', { name: 'Umsätze' })

    fireEvent.change(screen.getByLabelText('Kategorie'), {
      target: { value: '1' },
    })
    fireEvent.change(screen.getByLabelText('Konto'), {
      target: { value: '2' },
    })
    fireEvent.change(screen.getByLabelText('Gebucht ab'), {
      target: { value: '2025-01-01' },
    })
    fireEvent.change(screen.getByLabelText('Gebucht bis'), {
      target: { value: '2025-12-31' },
    })
    fireEvent.change(screen.getByLabelText('Mindestbetrag'), {
      target: { value: '49,99' },
    })
    fireEvent.click(screen.getByRole('checkbox', { name: /Auch Einnahmen/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Anwenden' }))

    await waitFor(() => expect(server.sent(SEARCH)).toHaveLength(2))
    expect(server.sent(SEARCH)[1]).toEqual({
      sort: 'amount',
      order: 'descending',
      page: 1,
      page_size: 50,
      category_id: 1,
      account_ids: [2],
      booked_from: '2025-01-01',
      booked_to: '2025-12-31',
      min_amount: '49.99',
      include_income: true,
    })
    expect(
      server.calls.every((call) => !call.path.includes('2025')),
    ).toBe(true)
  })

  it('refuses an invalid minimum before any request', async () => {
    const server = serve()
    render(<MissingProofPage />)
    await screen.findByRole('table', { name: 'Umsätze' })

    fireEvent.change(screen.getByLabelText('Mindestbetrag'), {
      target: { value: '1.234' },
    })

    expect(screen.getByText('Ein Betrag wie 50 oder 49,99')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Anwenden' })).toBeDisabled()
    expect(server.sent(SEARCH)).toHaveLength(1)
  })

  it('saves the minimum as the default', async () => {
    const server = serve({
      'PUT /api/missing-proof/settings': () => ({
        body: { min_amount: '20.00' },
      }),
    })
    render(<MissingProofPage />)
    await screen.findByRole('table', { name: 'Umsätze' })

    fireEvent.change(screen.getByLabelText('Mindestbetrag'), {
      target: { value: '20' },
    })
    fireEvent.click(
      screen.getByRole('button', { name: 'Mindestbetrag als Standard speichern' }),
    )

    expect(
      await screen.findByText('Der Mindestbetrag wurde als Standard gespeichert.'),
    ).toBeInTheDocument()
    expect(server.sent('PUT /api/missing-proof/settings')).toEqual([
      { min_amount: '20' },
    ])
  })

  it('sorts by date on request', async () => {
    const server = serve()
    render(<MissingProofPage />)
    await screen.findByRole('table', { name: 'Umsätze' })

    fireEvent.click(screen.getByRole('button', { name: 'Buchung' }))

    await waitFor(() => expect(server.sent(SEARCH)).toHaveLength(2))
    expect(server.sent(SEARCH)[1]).toMatchObject({
      sort: 'booking_date',
      order: 'descending',
    })
  })

  it('marks a transaction as needing no proof and loads the list again', async () => {
    let listed = [insured()]
    const server = serve({
      [SEARCH]: () => ({ body: result(listed) }),
      'PUT /api/missing-proof/exemptions/11': () => {
        listed = []
        return {
          body: { reason: 'Barzahlung', exempted_at: '2026-04-01T10:00:00Z' },
        }
      },
    })
    render(<MissingProofPage />)
    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Für Erfundene Versicherung ist kein Beleg nötig',
      }),
    )
    const dialog = await screen.findByRole('dialog', { name: 'Kein Beleg nötig' })
    const save = within(dialog).getByRole('button', { name: 'Markieren' })
    expect(save).toBeDisabled()
    fireEvent.change(within(dialog).getByLabelText(/Kurze Begründung/), {
      target: { value: '  Barzahlung ' },
    })
    fireEvent.click(save)

    expect(await screen.findByText('Hier fehlt kein Beleg.')).toBeInTheDocument()
    expect(server.sent('PUT /api/missing-proof/exemptions/11')).toEqual([
      { reason: 'Barzahlung' },
    ])
  })

  it('opens the details to find receipts', async () => {
    serve({
      'GET /api/transactions/11': () => ({ body: detail() }),
      'GET /api/rules': () => ({ body: [] }),
    })
    render(<MissingProofPage />)
    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Belege für Erfundene Versicherung suchen',
      }),
    )

    const dialog = await screen.findByRole('dialog', { name: 'Umsatz' })
    expect(
      await within(dialog).findByRole('button', { name: 'Kein Beleg nötig' }),
    ).toBeInTheDocument()
  })

  it('shows a mark in the details and undoes it', async () => {
    const server = serve({
      'GET /api/transactions/11': () => ({
        body: detail({
          proof_exemption: {
            reason: 'Barzahlung',
            exempted_at: '2026-04-01T10:00:00Z',
          },
        }),
      }),
      'GET /api/rules': () => ({ body: [] }),
      'DELETE /api/missing-proof/exemptions/11': () => ({ status: 204 }),
    })
    render(<MissingProofPage />)
    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Belege für Erfundene Versicherung suchen',
      }),
    )
    const dialog = await screen.findByRole('dialog', { name: 'Umsatz' })
    expect(
      await within(dialog).findByText(/Kein Beleg nötig: Barzahlung/),
    ).toBeInTheDocument()

    fireEvent.click(
      within(dialog).getByRole('button', { name: 'Doch einen Beleg verlangen' }),
    )

    expect(
      await within(dialog).findByText(/Ein Beleg wird erwartet/),
    ).toBeInTheDocument()
    expect(server.sent('DELETE /api/missing-proof/exemptions/11')).toHaveLength(1)
  })

  it('lists contracts and series without a contract document', async () => {
    serve({
      [OBLIGATIONS]: () => ({
        body: obligations({
          contracts: [
            {
              id: 3,
              name: 'Erfundene Haftpflicht',
              provider: 'Erfundene AG',
              series_ids: [4],
            },
          ],
          series: [
            {
              id: 5,
              name: 'Erfundenes Streaming',
              interval: 'monthly',
              currency: 'EUR',
              currency_exponent: 2,
              latest_amount_minor: -999,
            },
          ],
        }),
      }),
    })
    render(<MissingProofPage />)

    const contracts = await screen.findByRole('list', { name: 'Verträge' })
    expect(contracts).toHaveTextContent('Erfundene Haftpflicht')
    expect(contracts).toHaveTextContent('Erfundene AG · bezahlende Abos: 1')
    const series = screen.getByRole('list', { name: 'Abos und Daueraufträge' })
    expect(series).toHaveTextContent('Erfundenes Streaming')
    expect(series).toHaveTextContent('monatlich · -9,99')

    const documents = within(contracts).getByRole('button', {
      name: 'Dokumente von Erfundene Haftpflicht',
    })
    fireEvent.click(documents)
    expect(documents).toHaveAttribute('aria-expanded', 'true')
  })

  it('says when nothing is missing for contracts and series', async () => {
    serve()
    render(<MissingProofPage />)

    expect(
      await screen.findByText('Jeder laufende Vertrag hat ein Vertragsdokument.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Jedes aktive Abo hat ein Vertragsdokument.'),
    ).toBeInTheDocument()
  })

  it('rejects a response of the wrong shape', async () => {
    serve({ [SEARCH]: () => ({ body: { items: 'none' } }) })
    render(<MissingProofPage />)

    expect(
      await screen.findByText(/Umsätze ohne Beleg konnten nicht geladen werden/),
    ).toBeInTheDocument()
  })
})
