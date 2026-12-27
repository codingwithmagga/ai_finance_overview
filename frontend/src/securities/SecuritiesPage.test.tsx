import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { formatDateTime } from '../format'
import { accounts, holding, priceSettings } from '../test/data'
import { fakeServer } from '../test/server'
import SecuritiesPage from './SecuritiesPage'

const HOLDINGS = 'GET /api/securities/holdings'
const depot = { id: 3, name: 'Depot (Test)', type: 'securities' }

function routes(holdings: unknown[], more = {}) {
  return {
    'GET /api/accounts': () => ({ body: [...accounts, depot] }),
    [HOLDINGS]: () => ({ body: { holdings } }),
    ...more,
  }
}

describe('securities page', () => {
  it('shows quantity and invested money, and no value without a price', async () => {
    fakeServer(routes([holding()]))
    render(<SecuritiesPage />)

    const table = await screen.findByRole('table', {
      name: 'Bestände von Depot (Test)',
    })
    const row = within(table).getByRole('row', { name: /Invented World ETF/ })
    expect(row).toHaveTextContent('ZZ00INVENT01')
    expect(row).toHaveTextContent('15,5')
    expect(row).toHaveTextContent(/^[^+]*1\.650,00\s€/)
    expect(row).toHaveTextContent(/2\.200,00\s€/)
    expect(row).toHaveTextContent(/700,00\s€/)
    // A gain carries its sign, because a gain is not a sum that was spent.
    expect(row).toHaveTextContent(/\+150,00\s€/)
    expect(row).toHaveTextContent('10.03.2026')
    expect(row).toHaveTextContent('kein Kurs')
    expect(screen.getByText(/Kursabruf ist ausgeschaltet/)).toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Kurse aktualisieren' }),
    ).not.toBeInTheDocument()
  })

  it('shows a realized loss with its minus sign', async () => {
    fakeServer(routes([holding({ realized_minor: -4000 })]))
    render(<SecuritiesPage />)

    const row = await screen.findByRole('row', { name: /Invented World ETF/ })
    expect(row).toHaveTextContent(/-40,00\s€/)
  })

  it('keeps currencies and accounts apart', async () => {
    fakeServer(
      routes([
        holding(),
        holding({ currency: 'USD', quantity: '3', name: 'Sample Corp', symbol: 'ZZ00SAMPLE02' }),
        holding({ account_id: 4, quantity: '9' }),
      ], {
        'GET /api/accounts': () => ({
          body: [...accounts, depot, { id: 4, name: 'Zweites Depot', type: 'securities' }],
        }),
      }),
    )
    render(<SecuritiesPage />)

    const first = await screen.findByRole('table', {
      name: 'Bestände von Depot (Test)',
    })
    expect(within(first).getAllByRole('row')).toHaveLength(3)
    expect(first).toHaveTextContent('$')
    const second = screen.getByRole('table', { name: 'Bestände von Zweites Depot' })
    expect(within(second).getAllByRole('row')).toHaveLength(2)
  })

  it('warns when more was sold than the imports show', async () => {
    fakeServer(routes([holding({ quantity: '-2', incomplete: true })]))
    render(<SecuritiesPage />)

    expect(
      await screen.findByText(/Mehr verkauft als importiert/),
    ).toBeInTheDocument()
  })

  it('says where to enter a missing cost', async () => {
    fakeServer(routes([holding({ cost_missing: true, invested_minor: 0 })]))
    render(<SecuritiesPage />)

    expect(await screen.findByText('Kaufpreis fehlt')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent(/Details der Einbuchung/)
  })

  const ISIN = 'PUT /api/securities/isin'
  const wkn = { symbol: 'INV001', takes_isin: true }

  it('lets the user enter the ISIN of a security known by its WKN', async () => {
    let isin: string | null = null
    const server = fakeServer(
      routes([], {
        [HOLDINGS]: () => ({ body: { holdings: [holding({ ...wkn, isin })] } }),
        'GET /api/securities/prices': () => ({
          body: priceSettings({ enabled: true, key_stored: true }),
        }),
        [ISIN]: () => {
          isin = 'ZZ00INVENT08'
          return { body: { symbol: 'INV001', isin } }
        },
      }),
    )
    render(<SecuritiesPage />)

    expect(await screen.findByText('ISIN fehlt')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent(/kein Kurs abgerufen/)
    fireEvent.click(
      screen.getByRole('button', {
        name: 'ISIN für Invented World ETF eintragen',
      }),
    )
    const dialog = within(screen.getByRole('dialog'))
    const save = dialog.getByRole('button', { name: 'ISIN speichern' })
    expect(save).toBeDisabled()
    fireEvent.change(dialog.getByLabelText('ISIN'), {
      target: { value: ' zz00invent08 ' },
    })
    fireEvent.click(save)

    expect(await screen.findByText('ISIN ZZ00INVENT08')).toBeInTheDocument()
    expect(server.sent(ISIN)).toEqual([
      { symbol: 'INV001', isin: 'zz00invent08' },
    ])
    expect(screen.queryByText('ISIN fehlt')).not.toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('removes an ISIN when the field is emptied', async () => {
    const server = fakeServer(
      routes([holding({ ...wkn, isin: 'ZZ00INVENT08' })], {
        [ISIN]: () => ({ body: { symbol: 'INV001', isin: null } }),
      }),
    )
    render(<SecuritiesPage />)

    fireEvent.click(await screen.findByRole('button', { name: /ändern/ }))
    const dialog = within(screen.getByRole('dialog'))
    fireEvent.change(dialog.getByLabelText('ISIN'), { target: { value: '' } })
    fireEvent.click(dialog.getByRole('button', { name: 'ISIN speichern' }))

    await waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
    expect(server.sent(ISIN)).toEqual([{ symbol: 'INV001', isin: null }])
  })

  it('keeps the dialog open when the ISIN is refused', async () => {
    fakeServer(
      routes([holding(wkn)], {
        [ISIN]: () => ({ status: 422, body: { detail: 'invalid_isin' } }),
      }),
    )
    render(<SecuritiesPage />)

    fireEvent.click(await screen.findByRole('button', { name: /eintragen/ }))
    const dialog = within(screen.getByRole('dialog'))
    fireEvent.change(dialog.getByLabelText('ISIN'), { target: { value: 'ZZ1' } })
    fireEvent.click(dialog.getByRole('button', { name: 'ISIN speichern' }))

    expect(
      await dialog.findByText(/Das ist keine gültige ISIN/),
    ).toBeInTheDocument()
  })

  it.each([
    ['has an ISIN already', {}],
    ['is no longer held', { ...wkn, quantity: '0' }],
  ])('asks for no ISIN of a security that %s', async (_, changes) => {
    fakeServer(routes([holding(changes)]))
    render(<SecuritiesPage />)

    await screen.findByRole('row', { name: /Invented World ETF/ })
    expect(screen.queryByText('ISIN fehlt')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /ISIN/ })).not.toBeInTheDocument()
  })

  it('says that a position is closed', async () => {
    fakeServer(routes([holding({ quantity: '0', invested_minor: 0 })]))
    render(<SecuritiesPage />)

    expect(await screen.findByText('Verkauft', { selector: 'span' })).toBeInTheDocument()
  })

  it('explains an empty state', async () => {
    fakeServer(routes([]))
    render(<SecuritiesPage />)

    expect(await screen.findByText(/Noch keine Käufe importiert/)).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('reports a failed request', async () => {
    fakeServer(routes([], { [HOLDINGS]: () => ({ status: 500, body: {} }) }))
    render(<SecuritiesPage />)

    expect(
      await screen.findByText(/Bestände konnten nicht geladen werden/),
    ).toBeInTheDocument()
  })

  it('rejects an answer of the wrong shape', async () => {
    fakeServer(routes([], { [HOLDINGS]: () => ({ body: { holdings: [{ symbol: 1 }] } }) }))
    render(<SecuritiesPage />)

    expect(
      await screen.findByText(/Bestände konnten nicht geladen werden/),
    ).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  const PRICES = 'GET /api/securities/prices'
  const REFRESH = 'POST /api/securities/prices/refresh'
  const FETCHED_AT = '2026-07-05T08:30:00+00:00'
  const priced = holding({
    price: '112.345',
    price_date: '2026-07-03',
    price_exchange: 'XETRA',
    market_value_minor: 174135,
    gain_minor: 9135,
  })

  it('fetches prices on request and shows value and gain', async () => {
    let fetched = false
    const on = () =>
      priceSettings({
        enabled: true,
        key_stored: true,
        last_success_at: fetched ? FETCHED_AT : null,
      })
    const server = fakeServer(
      routes([], {
        [HOLDINGS]: () => ({ body: { holdings: [fetched ? priced : holding()] } }),
        [PRICES]: () => ({ body: on() }),
        [REFRESH]: () => {
          fetched = true
          return { body: on() }
        },
      }),
    )
    render(<SecuritiesPage />)

    expect(await screen.findByText(/noch keine Kurse abgerufen/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Kurse aktualisieren' }))

    expect(
      await screen.findByText(new RegExp(formatDateTime(FETCHED_AT))),
    ).toBeInTheDocument()
    const row = screen.getByRole('row', { name: /Invented World ETF/ })
    expect(row).toHaveTextContent(/112,345\s€/)
    expect(row).toHaveTextContent('03.07.2026, XETRA')
    expect(row).toHaveTextContent(/1\.741,35\s€/)
    expect(row).toHaveTextContent(/\+91,35\s€/)
    expect(server.sent(REFRESH)).toHaveLength(1)
  })

  it('reports a failed fetch and shows the prices that arrived', async () => {
    let tried = false
    fakeServer(
      routes([], {
        [HOLDINGS]: () => ({ body: { holdings: [tried ? priced : holding()] } }),
        [PRICES]: () => ({ body: priceSettings({ enabled: true }) }),
        [REFRESH]: () => {
          tried = true
          return { status: 502, body: { detail: 'prices_limit_reached' } }
        },
      }),
    )
    render(<SecuritiesPage />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Kurse aktualisieren' }),
    )

    expect(await screen.findByText(/für heute sind aufgebraucht/)).toBeInTheDocument()
    expect(await screen.findByText('03.07.2026, XETRA')).toBeInTheDocument()
  })

  it('marks a converted price of a cryptocurrency', async () => {
    fakeServer(
      routes([
        holding({
          symbol: 'BTC',
          name: 'Bitcoin',
          price: '44035.996165',
          price_date: '2026-07-04',
          price_exchange: 'CC',
          price_converted_from: 'USD',
        }),
      ]),
    )
    render(<SecuritiesPage />)

    const row = await screen.findByRole('row', { name: /Bitcoin/ })
    expect(row).toHaveTextContent(/44\.036,00\s€/)
    expect(row).toHaveTextContent('04.07.2026, Krypto')
    expect(row).toHaveTextContent('aus USD umgerechnet')
  })

  it('tells when the last automatic fetch failed', async () => {
    fakeServer(
      routes([priced], {
        [PRICES]: () => ({
          body: priceSettings({
            enabled: true,
            daily: true,
            last_attempt_at: FETCHED_AT,
            last_problem: 'prices_unreachable',
          }),
        }),
      }),
    )
    render(<SecuritiesPage />)

    expect(
      await screen.findByText(/ist gescheitert: EODHD ist nicht erreichbar/),
    ).toBeInTheDocument()
  })
})
