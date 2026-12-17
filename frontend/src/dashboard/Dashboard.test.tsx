import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import App from '../App'
import { dashboard } from '../test/data'
import { fakeServer } from '../test/server'

describe('Dashboard', () => {
  it('shows income, expense, and difference per month with a table', async () => {
    fakeServer()

    render(<App />)

    const table = await screen.findByRole('table', {
      name: 'Einnahmen, Ausgaben und Differenz pro Monat',
    })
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

    const table = await screen.findByRole('table', {
      name: 'Einnahmen, Ausgaben und Differenz pro Monat',
    })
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

  it('shows uncategorized amounts and the categories as a table', async () => {
    fakeServer()

    render(<App />)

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
    fireEvent.click(
      await screen.findByRole('button', {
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

  it('shows the known balances with a table', async () => {
    fakeServer()

    render(<App />)

    const table = await screen.findByRole('table', {
      name: 'Bekannte Kontostände EUR',
    })
    expect(within(table).getByText('31.01.2026')).toBeInTheDocument()
    expect(
      within(table).getByText('1.200,00 €', { exact: false }),
    ).toBeInTheDocument()
  })

  it('marks a computed building savings balance as computed', async () => {
    fakeServer({
      'GET /api/accounts': () => ({
        body: [{ id: 5, name: 'Bausparen (Test)', type: 'building_savings' }],
      }),
      'POST /api/dashboard': () => ({
        body: dashboard({
          balances: [
            {
              account_id: 5,
              currency: 'EUR',
              currency_exponent: 2,
              computed: true,
              points: [{ date: '2026-01-31', balance_minor: 158805 }],
            },
          ],
        }),
      }),
    })

    render(<App />)

    const table = await screen.findByRole('table', {
      name: 'Bekannte Kontostände EUR',
    })
    expect(
      within(table).getByText('Bausparen (Test) (berechnet)'),
    ).toBeInTheDocument()
  })

  it('refuses balances without the computed flag', async () => {
    const withoutFlag: Record<string, unknown> = { ...dashboard().balances[0] }
    delete withoutFlag.computed
    fakeServer({
      'POST /api/dashboard': () => ({
        body: dashboard({ balances: [withoutFlag] }),
      }),
    })

    render(<App />)

    expect(
      await screen.findByText('Die Übersicht konnte nicht geladen werden'),
    ).toBeInTheDocument()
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

    await screen.findByRole('table', {
      name: 'Einnahmen, Ausgaben und Differenz pro Monat',
    })
    expect(server.sent('POST /api/dashboard').at(-1)).toEqual({
      account_ids: [2],
      months: 24,
    })
  })

  it('says so when there is no data', async () => {
    fakeServer({
      'POST /api/dashboard': () => ({
        body: { months: [], currencies: [], gaps: [], balances: [] },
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
