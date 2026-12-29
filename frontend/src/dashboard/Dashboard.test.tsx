import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import App from '../App'
import { dashboard, dashboardMonth, netWorth } from '../test/data'
import { fakeServer } from '../test/server'

// The first test also waits for the page to load on first use.
const SLOW = { timeout: 20_000 }

async function openTable() {
  fireEvent.click(await screen.findByRole('button', { name: 'Tabelle' }, SLOW))
  return screen.findByRole('table', {
    name: 'Einnahmen, Ausgaben und Differenz pro Monat',
  })
}

async function openCategories() {
  fireEvent.click(
    await screen.findByRole('button', { name: 'Navigation öffnen' }),
  )
  fireEvent.click(await screen.findByRole('button', { name: 'Nach Kategorie' }))
  return screen.findByRole('heading', { level: 1, name: 'Nach Kategorie' })
}

describe('Dashboard', () => {
  it('shows income, expense, and difference per month with a table', async () => {
    fakeServer()

    render(<App />)

    const table = await openTable()
    const rows = within(table).getAllByRole('row')
    expect(rows[1]).toHaveTextContent('Jan. 2026')
    expect(rows[1]).toHaveTextContent('+2.500,00')
    expect(rows[1]).toHaveTextContent('-419,99')
    expect(rows[1]).toHaveTextContent('+2.080,01')
    expect(
      screen.getByRole('img', {
        name: 'Säulendiagramm der Einnahmen und Ausgaben pro Monat',
      }),
    ).toBeInTheDocument()
  })

  it('marks incomplete months and lists gaps', async () => {
    fakeServer()

    render(<App />)

    const table = await openTable()
    const rows = within(table).getAllByRole('row')
    expect(rows[1]).toHaveTextContent('vollständig')
    expect(rows[1]).not.toHaveTextContent('unvollständig')
    expect(rows[2]).toHaveTextContent('unvollständig')
    expect(
      screen.getByText(/Mindestens ein Monat ist unvollständig/),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/keine Daten vom 01\.03\.2026 bis 10\.03\.2026/),
    ).toBeInTheDocument()
  })

  it('says how far the running month is current instead of warning', async () => {
    fakeServer({
      'POST /api/dashboard': () => ({
        body: dashboard({
          months: [
            dashboardMonth('2026-01'),
            dashboardMonth('2026-02', false, '2026-02-20'),
          ],
        }),
      }),
    })

    render(<App />)

    const rows = within(await openTable()).getAllByRole('row')
    expect(rows[2]).toHaveTextContent('aktuell bis 20.02.2026')
    expect(rows[2]).not.toHaveTextContent('unvollständig')
    expect(
      screen.queryByText(/Mindestens ein Monat ist unvollständig/),
    ).not.toBeInTheDocument()
  })

  it('shows uncategorized amounts and the categories on their own page', async () => {
    fakeServer()

    render(<App />)
    await openCategories()

    expect(
      await screen.findByText(/Ohne Kategorie: -12,00/),
    ).toBeInTheDocument()
    const table = screen.getByRole('table', {
      name: 'Beträge pro Kategorie und Monat',
    })
    expect(within(table).getByText('Wohnen')).toBeInTheDocument()
    expect(within(table).getByText('Ohne Kategorie')).toBeInTheDocument()
  })

  it('opens the transactions behind a figure with matching filters', async () => {
    const server = fakeServer()

    render(<App />)
    await openTable()
    fireEvent.click(
      screen.getByRole('button', {
        name: /^-419,99.*Ausgaben Jan\. 2026 anzeigen$/,
      }),
    )

    expect(
      await screen.findByRole('heading', { name: 'Umsätze' }),
    ).toBeInTheDocument()
    await screen.findByText('Summen der gefundenen Umsätze')
    expect(server.sent('POST /api/transactions/search').at(-1)).toMatchObject({
      booked_from: '2026-01-01',
      booked_to: '2026-01-28',
      currency: 'EUR',
      direction: 'expense',
      status: 'booked',
      transfer: false,
    })
  })

  it('opens a category in a month', async () => {
    const server = fakeServer()

    render(<App />)
    await openCategories()
    const table = await screen.findByRole('table', {
      name: 'Beträge pro Kategorie und Monat',
    })
    const [first] = within(table).getAllByRole('button')
    if (!first) throw new Error('No figure to click')
    fireEvent.click(first)

    await screen.findByText('Summen der gefundenen Umsätze')
    expect(server.sent('POST /api/transactions/search').at(-1)).toMatchObject({
      category_id: 1,
      currency: 'EUR',
      status: 'booked',
    })
  })

  it('opens the uncategorized transactions', async () => {
    const server = fakeServer()

    render(<App />)
    await openCategories()
    fireEvent.click(
      await screen.findByRole('button', { name: 'Ohne Kategorie anzeigen' }),
    )

    await screen.findByText('Summen der gefundenen Umsätze')
    expect(server.sent('POST /api/transactions/search').at(-1)).toMatchObject({
      uncategorized: true,
      booked_from: '2026-01-01',
      booked_to: '2026-02-28',
    })
  })

  it('shows every currency in its own section', async () => {
    const base = dashboard()
    fakeServer({
      'POST /api/dashboard': () => ({
        body: {
          ...base,
          currencies: [
            ...base.currencies,
            { ...base.currencies[0], currency: 'USD' },
          ],
        },
      }),
    })

    render(<App />)

    expect(
      await screen.findByRole('heading', { name: 'Währung EUR' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('heading', { name: 'Währung USD' }),
    ).toBeInTheDocument()
    expect(screen.getByText(/nicht zusammengerechnet/)).toBeInTheDocument()
  })

  it('shows the total of all accounts with the value of each', async () => {
    fakeServer()

    render(<App />)

    expect(
      await screen.findByRole('heading', { name: 'Gesamtsaldo' }),
    ).toBeInTheDocument()
    expect(screen.getByText('1.071,55 €')).toBeInTheDocument()
    const table = screen.getByRole('table', {
      name: 'Wert der einzelnen Konten',
    })
    const rows = within(table).getAllByRole('row')
    expect(rows[1]).toHaveTextContent('Girokonto (Test)')
    expect(rows[1]).toHaveTextContent('Saldo laut Auszug')
    expect(rows[1]).toHaveTextContent('28.02.2026')
    expect(rows[1]).toHaveTextContent('1.195,00 €')
    expect(rows[2]).toHaveTextContent('-123,45 €')
    expect(screen.queryByText(/nennt keinen Kontostand/)).toBeNull()
  })

  it('marks the cost of securities as no market value', async () => {
    fakeServer({
      'GET /api/accounts': () => ({
        body: [{ id: 5, name: 'Depot (Test)', type: 'securities' }],
      }),
      'GET /api/net-worth': () => ({
        body: netWorth({
          accounts: [
            {
              account_id: 5,
              currency: 'EUR',
              currency_exponent: 2,
              value_minor: 107155,
              as_of: '2026-02-10',
              basis: 'cost',
              incomplete: true,
            },
          ],
        }),
      }),
    })

    render(<App />)

    const table = await screen.findByRole('table', {
      name: 'Wert der einzelnen Konten',
    })
    expect(
      within(table).getByText(/Einstandswert, kein Kurswert/),
    ).toHaveTextContent('unvollständig')
  })

  it('shows holdings with and without a price in rows of their own', async () => {
    const depot = {
      account_id: 5,
      currency: 'EUR',
      currency_exponent: 2,
      incomplete: false,
    }
    fakeServer({
      'GET /api/accounts': () => ({
        body: [{ id: 5, name: 'Depot (Test)', type: 'securities' }],
      }),
      'GET /api/net-worth': () => ({
        body: netWorth({
          accounts: [
            {
              ...depot,
              value_minor: 5000,
              as_of: '2026-01-12',
              basis: 'cost',
            },
            {
              ...depot,
              value_minor: 33000,
              as_of: '2026-03-02',
              basis: 'market',
            },
          ],
        }),
      }),
    })

    render(<App />)

    const table = await screen.findByRole('table', {
      name: 'Wert der einzelnen Konten',
    })
    const atCost = within(table).getByRole('row', { name: /Einstandswert/ })
    const atMarket = within(table).getByRole('row', { name: /02\.03\.2026/ })
    expect(atCost).toHaveTextContent('Einstandswert, kein Kurswert')
    expect(atCost).toHaveTextContent('50,00 €')
    expect(
      within(atMarket).getByRole('cell', { name: 'Kurswert' }),
    ).toBeInTheDocument()
    expect(atMarket).toHaveTextContent('02.03.2026')
    expect(atMarket).toHaveTextContent('330,00 €')
  })

  it('splits a securities account into holdings and cash', async () => {
    const depot = { account_id: 5, currency: 'EUR', currency_exponent: 2 }
    fakeServer({
      'GET /api/accounts': () => ({
        body: [{ id: 5, name: 'Broker (Test)', type: 'securities' }],
      }),
      'GET /api/net-worth': () => ({
        body: netWorth({
          accounts: [
            {
              ...depot,
              value_minor: 33000,
              as_of: '2026-03-02',
              basis: 'market',
              incomplete: false,
            },
            {
              ...depot,
              value_minor: -1500,
              as_of: '2026-03-05',
              basis: 'computed',
              incomplete: true,
            },
          ],
        }),
      }),
    })

    render(<App />)

    const holdings = await screen.findByRole('row', {
      name: /Broker \(Test\) – Depot/,
    })
    expect(holdings).toHaveTextContent('330,00 €')
    const cash = screen.getByRole('row', { name: /Broker \(Test\) – Guthaben/ })
    expect(cash).toHaveTextContent('aus den Buchungen berechnet')
    expect(cash).toHaveTextContent('Das Guthaben ist negativ')
    expect(cash).toHaveTextContent('-15,00 €')
    expect(
      screen.getByText(/nennt keinen Kontostand.*bis zur Eröffnung/),
    ).toBeInTheDocument()
  })

  it('names the accounts without a known value', async () => {
    fakeServer({
      'GET /api/net-worth': () => ({
        body: netWorth({ missing_account_ids: [2] }),
      }),
    })

    render(<App />)

    expect(
      await screen.findByText(/nicht mitgezählt: Karte \(Test\)/),
    ).toBeInTheDocument()
  })

  it('opens the history of the total on request', async () => {
    fakeServer()

    render(<App />)
    const toggle = await screen.findByRole('button', { name: 'Verlauf' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(
      screen.queryByRole('img', {
        name: 'Liniendiagramm des Gesamtsaldos EUR',
      }),
    ).not.toBeInTheDocument()

    fireEvent.click(toggle)

    expect(
      screen.getByRole('img', { name: 'Liniendiagramm des Gesamtsaldos EUR' }),
    ).toBeInTheDocument()
    const table = screen.getByRole('table', {
      name: 'Gesamtsaldo EUR im Verlauf',
    })
    expect(within(table).getAllByRole('row')[1]).toHaveTextContent('28.02.2026')
  })

  it('keeps the total independent of the chosen account', async () => {
    const server = fakeServer()

    render(<App />)
    await screen.findByText('1.071,55 €')
    fireEvent.change(screen.getByLabelText('Konto'), {
      target: { value: '2' },
    })
    await openTable()

    expect(server.sent('GET /api/net-worth')).toHaveLength(1)
    expect(screen.getByText('1.071,55 €')).toBeInTheDocument()
  })

  it('refuses a value without its basis', async () => {
    const withoutBasis: Record<string, unknown> = {
      ...netWorth().accounts[0],
    }
    delete withoutBasis.basis
    fakeServer({
      'GET /api/net-worth': () => ({
        body: netWorth({ accounts: [withoutBasis] }),
      }),
    })

    render(<App />)

    expect(
      await screen.findByText('Der Gesamtsaldo konnte nicht geladen werden'),
    ).toBeInTheDocument()
  })

  it('shows the figures of a month while the pointer rests on it', async () => {
    fakeServer()

    render(<App />)
    const chart = await screen.findByRole('img', {
      name: 'Säulendiagramm der Einnahmen und Ausgaben pro Monat',
    })
    const [january] = within(chart).getAllByTestId('bar-hover-area')
    if (!january) throw new Error('No month to hover')
    fireEvent.mouseEnter(january)

    const tooltip = screen.getByRole('tooltip')
    expect(tooltip).toHaveTextContent('Jan. 2026')
    expect(tooltip).toHaveTextContent('Einnahmen: +2.500,00 €')
    expect(tooltip).toHaveTextContent('Ausgaben: -419,99 €')
    expect(tooltip).toHaveTextContent('Differenz: +2.080,01 €')

    fireEvent.mouseLeave(chart)
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument()
  })

  it('shows neither the difference trend nor the categories', async () => {
    fakeServer()

    render(<App />)
    await screen.findByRole('heading', { name: 'Gesamtsaldo' })

    expect(
      screen.queryByRole('img', {
        name: 'Liniendiagramm der Differenz pro Monat',
      }),
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('table', { name: 'Beträge pro Kategorie und Monat' }),
    ).not.toBeInTheDocument()
  })

  it('sends the chosen account and period', async () => {
    const server = fakeServer()

    render(<App />)
    await screen.findByRole('heading', { name: 'Übersicht' })
    fireEvent.change(screen.getByLabelText('Konto'), {
      target: { value: '2' },
    })
    fireEvent.change(screen.getByLabelText('Zeitraum'), {
      target: { value: '24' },
    })

    await openTable()
    expect(server.sent('POST /api/dashboard').at(-1)).toEqual({
      account_ids: [2],
      months: 24,
    })
  })

  it('says so when there is no data', async () => {
    fakeServer({
      'POST /api/dashboard': () => ({
        body: { months: [], currencies: [], gaps: [] },
      }),
    })

    render(<App />)

    expect(
      await screen.findByText(/Noch keine gebuchten Umsätze/),
    ).toBeInTheDocument()
  })

  it('refuses an answer of the wrong shape', async () => {
    fakeServer({ 'POST /api/dashboard': () => ({ body: { months: 3 } }) })

    render(<App />)

    expect(
      await screen.findByText('Die Übersicht konnte nicht geladen werden'),
    ).toBeInTheDocument()
  })
})
