import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { detail, found, item, linkedTransfer, suggestion } from '../test/data'
import { fakeServer } from '../test/server'
import TransactionsPage from '../transactions/TransactionsPage'
import TransfersPage from './TransfersPage'

const DETECT = 'POST /api/transfers/detect'
const LIST = 'GET /api/transfers?page=1&page_size=50'

function routes(
  suggestions: unknown[] = [],
  linked: unknown[] = [],
  count = 0,
) {
  return {
    [DETECT]: () => ({ body: { linked: count, suggestions } }),
    [LIST]: () => ({ body: { items: linked, total: linked.length } }),
  }
}

describe('transfers page', () => {
  it('pages through the linked pairs with a chosen page size', async () => {
    const sixty = () => ({ body: { items: [linkedTransfer()], total: 60 } })
    const server = fakeServer({
      ...routes(),
      [LIST]: sixty,
      'GET /api/transfers?page=1&page_size=25': sixty,
      'GET /api/transfers?page=3&page_size=25': sixty,
    })
    render(<TransfersPage />)

    expect(await screen.findByText('Seite 1 von 2')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Einträge pro Seite'), {
      target: { value: '25' },
    })
    expect(await screen.findByText('Seite 1 von 3')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Letzte Seite' }))

    expect(await screen.findByText('Seite 3 von 3')).toBeInTheDocument()
    expect(server.sent('GET /api/transfers?page=3&page_size=25')).toHaveLength(
      1,
    )
  })

  it('keeps its own remembered page size', async () => {
    const sixty = () => ({ body: { items: [linkedTransfer()], total: 60 } })
    fakeServer({
      ...routes(),
      [LIST]: sixty,
      'GET /api/transfers?page=1&page_size=10': sixty,
      'POST /api/transactions/search': () => ({
        body: found({ matching_count: 120 }),
      }),
    })
    const transfers = render(<TransfersPage />)
    fireEvent.change(await screen.findByLabelText('Einträge pro Seite'), {
      target: { value: '10' },
    })
    expect(await screen.findByText('Seite 1 von 6')).toBeInTheDocument()
    transfers.unmount()

    const transactions = render(<TransactionsPage />)
    expect(await screen.findByText('Seite 1 von 3')).toBeInTheDocument()
    transactions.unmount()

    render(<TransfersPage />)
    expect(await screen.findByText('Seite 1 von 6')).toBeInTheDocument()
  })

  it('searches on opening and says how many pairs it linked', async () => {
    const server = fakeServer(routes([], [linkedTransfer()], 2))
    render(<TransfersPage />)

    expect(
      await screen.findByText('2 eindeutige Paare wurden verknüpft.'),
    ).toBeInTheDocument()
    expect(server.sent(DETECT)).toHaveLength(1)
    const table = screen.getByRole('table', { name: 'Verknüpfte Umbuchungen' })
    expect(within(table).getByText('-70,00 €', { exact: false })).toBeVisible()
    expect(
      screen.getByText('Keine Vorschläge, über die du entscheiden musst.'),
    ).toBeInTheDocument()
  })

  it('shows a pair for decision and links it only on request', async () => {
    const server = fakeServer({
      ...routes([suggestion()]),
      'POST /api/transfers': () => ({ status: 201, body: linkedTransfer() }),
    })
    render(<TransfersPage />)

    const row = await screen.findByRole('row', { name: /Sparrate|Girokonto/ })
    expect(row).toHaveTextContent('Mehrere Umsätze kommen in Frage')
    expect(server.sent('POST /api/transfers')).toEqual([])

    fireEvent.click(screen.getByRole('button', { name: /verknüpfen$/ }))

    expect(await screen.findAllByRole('table')).toBeTruthy()
    expect(server.sent('POST /api/transfers')).toEqual([
      { transaction_ids: [21, 22] },
    ])
    await waitFor(() => expect(server.sent(DETECT).length).toBeGreaterThan(1))
  })

  it('rejects a suggested pair', async () => {
    const server = fakeServer({
      ...routes([suggestion({ certainty: 'unconfirmed' })]),
      'POST /api/transfers/rejections': () => ({ status: 204 }),
    })
    render(<TransfersPage />)

    expect(
      await screen.findByText(/nicht beide Seiten nennen das Konto/),
    ).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /ablehnen$/ }))

    await screen.findByRole('table')
    expect(server.sent('POST /api/transfers/rejections')).toEqual([
      { transaction_ids: [21, 22] },
    ])
  })

  it('unlinks a transfer', async () => {
    const server = fakeServer({
      ...routes([], [linkedTransfer()]),
      'DELETE /api/transfers/3': () => ({ status: 204 }),
    })
    render(<TransfersPage />)

    fireEvent.click(await screen.findByRole('button', { name: /lösen$/ }))

    await screen.findByRole('table')
    expect(
      server.calls.filter((c) => c.method === 'DELETE').map((c) => c.path),
    ).toEqual(['/api/transfers/3'])
  })

  it('lists a one-sided transfer', async () => {
    const single = linkedTransfer({
      transactions: [
        item({
          id: 41,
          amount_minor: -3000,
          transfer: { id: 4, source: 'manual', paired: false },
        }),
      ],
      id: 4,
      source: 'manual',
    })
    fakeServer(routes([], [single]))
    render(<TransfersPage />)

    expect(
      await screen.findByRole('button', { name: /^Einseitige Umbuchung/ }),
    ).toBeInTheDocument()
  })

  it('reports an invalid answer and a refused action', async () => {
    fakeServer({
      ...routes([suggestion()]),
      'POST /api/transfers': () => ({
        status: 409,
        body: { detail: 'already_linked' },
      }),
    })
    render(<TransfersPage />)

    fireEvent.click(await screen.findByRole('button', { name: /verknüpfen$/ }))

    expect(await screen.findByText('Aktion fehlgeschlagen')).toBeInTheDocument()
    expect(screen.getByText(/schon Teil einer Umbuchung/)).toBeInTheDocument()
  })

  it('fails visibly if the answer has the wrong shape', async () => {
    fakeServer({ [DETECT]: () => ({ body: { linked: 'many' } }) })
    render(<TransfersPage />)

    expect(
      await screen.findByText('Umbuchungen konnten nicht geladen werden'),
    ).toBeInTheDocument()
  })
})

describe('transfers in the transaction list', () => {
  const mark = { id: 3, source: 'auto', paired: true }

  it('marks transfers, leaves them out of the sums, and filters them', async () => {
    const server = fakeServer({
      'POST /api/transactions/search': () => ({
        body: found({
          items: [item({ transfer: mark })],
          transfer_count: 2,
        }),
      }),
    })
    render(<TransactionsPage />)

    const row = await screen.findByRole('row', { name: /Buchladen/ })
    expect(row).toHaveTextContent('Umbuchung')
    expect(
      screen.getByText(
        '2 Umbuchungen zwischen eigenen Konten sind nicht eingerechnet.',
      ),
    ).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Umbuchungen'), {
      target: { value: 'only' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Anwenden' }))
    await screen.findByRole('row', { name: /Buchladen/ })
    const bodies = server.sent('POST /api/transactions/search')
    expect(bodies.at(-1)).toMatchObject({ transfer: true })
  })

  it('links two selected transactions by hand', async () => {
    const server = fakeServer({
      'POST /api/transactions/search': () => ({
        body: found({
          items: [item({ id: 11 }), item({ id: 12, amount_minor: 1990 })],
        }),
      }),
      'POST /api/transfers': () => ({ status: 201, body: linkedTransfer() }),
    })
    render(<TransactionsPage />)
    const boxes = await screen.findAllByRole('checkbox', {
      name: /Umsatz Buchladen Eselsohr auswählen/,
    })
    boxes.forEach((box) => fireEvent.click(box))

    fireEvent.click(
      screen.getByRole('button', { name: 'Als Umbuchung verknüpfen' }),
    )

    expect(await screen.findByText('Umbuchung verknüpft.')).toBeInTheDocument()
    expect(server.sent('POST /api/transfers')).toEqual([
      { transaction_ids: [11, 12] },
    ])
  })

  it('marks one transaction as a transfer from its details', async () => {
    const server = fakeServer({
      'GET /api/transactions/11': () => ({ body: detail() }),
      'POST /api/transfers': () => ({
        status: 201,
        body: linkedTransfer({
          transactions: [
            item({ transfer: { id: 9, source: 'manual', paired: false } }),
          ],
        }),
      }),
    })
    render(<TransactionsPage />)
    fireEvent.click(await screen.findByRole('button', { name: /Details zu/ }))
    const dialog = within(await screen.findByRole('dialog'))

    fireEvent.click(
      await dialog.findByRole('button', { name: /Als Umbuchung markieren/ }),
    )

    expect(
      await dialog.findByText(/Gegenbuchung nicht importiert/),
    ).toBeInTheDocument()
    expect(server.sent('POST /api/transfers')).toEqual([
      { transaction_ids: [11] },
    ])
    expect(
      dialog.getByRole('button', { name: 'Verknüpfung lösen' }),
    ).toBeInTheDocument()
  })
})
