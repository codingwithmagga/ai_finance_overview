import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { accounts, holding } from '../test/data'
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
  it('shows quantity and invested money per security, without prices', async () => {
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
    expect(within(table).queryByText(/Kurs/)).not.toBeInTheDocument()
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
})
