import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { fakeServer } from '../test/server'
import BuildingSavingsPage from './BuildingSavingsPage'

const LIST = 'GET /api/building-savings'
const SAVE = 'PUT /api/building-savings/5'

function savings(changes: Record<string, unknown> = {}) {
  return {
    account_id: 5,
    name: 'Bausparen (Test)',
    contract_sum_minor: 3000000,
    contract_sum_currency: 'EUR',
    contract_sum_exponent: 2,
    tariff: 'Erfundener Tarif',
    contract_start: '2020-02-01',
    interest_rate: '0.1',
    rating_figure: '123.456',
    rating_date: '2026-12-31',
    balances: [{ currency: 'EUR', currency_exponent: 2, balance_minor: 158805 }],
    last_booking_date: '2026-01-15',
    ...changes,
  }
}

const EMPTY = {
  contract_sum_minor: null,
  contract_sum_currency: null,
  contract_sum_exponent: null,
  tariff: null,
  contract_start: null,
  interest_rate: null,
  rating_figure: null,
  rating_date: null,
  balances: [],
  last_booking_date: null,
}

function change(dialog: HTMLElement, label: string, value: string) {
  fireEvent.change(within(dialog).getByLabelText(label), { target: { value } })
}

function openDialog() {
  return screen
    .findByRole('button', { name: 'Vertragsdaten von Bausparen (Test) bearbeiten' })
    .then((button) => {
      fireEvent.click(button)
      return screen.getByRole('dialog')
    })
}

describe('building savings page', () => {
  it('shows the computed balance and the terms', async () => {
    fakeServer({ [LIST]: () => ({ body: [savings()] }) })
    render(<BuildingSavingsPage />)

    const card = await screen.findByRole('region', { name: 'Bausparen (Test)' })
    expect(card).toHaveTextContent(/\+1\.588,05\s€/)
    expect(card).toHaveTextContent('berechnet, letzte Buchung am 15.01.2026')
    const terms = within(card).getByLabelText(
      'Vertragsdaten von Bausparen (Test)',
    )
    expect(terms).toHaveTextContent(/Bausparsumme:\s*30\.000,00\s€/)
    expect(terms).toHaveTextContent('Erfundener Tarif')
    expect(terms).toHaveTextContent('01.02.2020')
    expect(terms).toHaveTextContent('0,1 %')
    expect(terms).toHaveTextContent('123,456 zum 31.12.2026')
    expect(screen.getByText(/bis zum Vertragsbeginn zurückreichen/)).toBeInTheDocument()
  })

  it('says what is not known yet', async () => {
    fakeServer({ [LIST]: () => ({ body: [savings(EMPTY)] }) })
    render(<BuildingSavingsPage />)

    const card = await screen.findByRole('region', { name: 'Bausparen (Test)' })
    expect(card).toHaveTextContent('Noch keine Buchungen importiert')
    expect(within(card).getAllByText('nicht angegeben')).toHaveLength(5)
  })

  it('shows each currency on its own', async () => {
    fakeServer({
      [LIST]: () => ({
        body: [
          savings({
            balances: [
              { currency: 'CHF', currency_exponent: 2, balance_minor: 700 },
              { currency: 'EUR', currency_exponent: 2, balance_minor: -1200 },
            ],
          }),
        ],
      }),
    })
    render(<BuildingSavingsPage />)

    const card = await screen.findByRole('region', { name: 'Bausparen (Test)' })
    expect(card).toHaveTextContent(/\+7,00\sCHF/)
    expect(card).toHaveTextContent(/-12,00\s€/)
  })

  it('explains how to start without building savings accounts', async () => {
    fakeServer({ [LIST]: () => ({ body: [] }) })
    render(<BuildingSavingsPage />)

    expect(
      await screen.findByText(/Lege unter „Konten“ ein Konto der Art Bausparvertrag an/),
    ).toBeInTheDocument()
  })

  it('saves changed terms in the notation of the backend', async () => {
    const server = fakeServer({
      [LIST]: () => ({ body: [savings()] }),
      [SAVE]: () => ({ body: savings() }),
    })
    render(<BuildingSavingsPage />)

    const dialog = await openDialog()
    expect(within(dialog).getByLabelText('Bausparsumme')).toHaveValue('30000,00')
    expect(within(dialog).getByLabelText('Guthabenzinssatz in %')).toHaveValue('0,1')
    change(dialog, 'Bausparsumme', '40.000,00')
    change(dialog, 'Guthabenzinssatz in %', '0,25')
    change(dialog, 'Tarif', '  ')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }))

    await vi.waitFor(() => expect(server.sent(SAVE)).toHaveLength(1))
    expect(server.sent(SAVE)[0]).toEqual({
      contract_sum: { amount: '40000.00', currency: 'EUR' },
      tariff: null,
      contract_start: '2020-02-01',
      interest_rate: '0.25',
      rating_figure: '123.456',
      rating_date: '2026-12-31',
    })
    await vi.waitFor(() =>
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument(),
    )
  })

  it('checks the form before sending it', async () => {
    const server = fakeServer({ [LIST]: () => ({ body: [savings(EMPTY)] }) })
    render(<BuildingSavingsPage />)

    const dialog = await openDialog()
    change(dialog, 'Bausparsumme', '0')
    change(dialog, 'Guthabenzinssatz in %', '100,5')
    change(dialog, 'Bewertungszahl', '12,5')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }))

    expect(
      await within(dialog).findByText(/Betrag größer als null/),
    ).toBeInTheDocument()
    expect(within(dialog).getByText(/zwischen 0 und 100/)).toBeInTheDocument()
    expect(within(dialog).getByText(/braucht ihren Stichtag/)).toBeInTheDocument()
    expect(server.sent(SAVE)).toEqual([])
  })

  it('shows why the backend refused the terms', async () => {
    fakeServer({
      [LIST]: () => ({ body: [savings()] }),
      [SAVE]: () => ({ status: 422, body: { detail: 'invalid_contract_sum' } }),
    })
    render(<BuildingSavingsPage />)

    const dialog = await openDialog()
    fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }))

    expect(
      await within(dialog).findByText(/Bausparsumme ist kein gültiger Betrag/),
    ).toBeInTheDocument()
  })

  it('refuses an answer of the wrong shape', async () => {
    fakeServer({
      [LIST]: () => ({ body: [savings({ interest_rate: 0.1 })] }),
    })
    render(<BuildingSavingsPage />)

    expect(
      await screen.findByText('Bausparverträge konnten nicht geladen werden'),
    ).toBeInTheDocument()
  })
})
