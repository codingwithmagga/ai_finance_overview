import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { categorySuggestions, item } from '../test/data'
import { fakeServer } from '../test/server'
import TransactionsPage from '../transactions/TransactionsPage'

const READ = 'GET /api/category-suggestions'
const START = 'POST /api/category-suggestions/run'
const CANCEL = 'DELETE /api/category-suggestions/run'
const ASSIGN = 'PUT /api/transactions/category'
const SLOW = { timeout: 20_000 }

function suggestion(id: number, name: string) {
  return {
    id,
    category_id: 4,
    transaction_ids: [id * 10, id * 10 + 1],
    examples: [
      item({ id: id * 10, counterparty_name: name, purpose: 'Karte\nBeleg 7' }),
    ],
  }
}

const FUEL = categorySuggestions({
  done: 1,
  total: 1,
  items: [suggestion(1, 'Tankstelle Nord')],
})

afterEach(() => vi.useRealTimers())

describe('category suggestions', () => {
  it('say where to switch them on and offer nothing', async () => {
    fakeServer()
    render(<TransactionsPage inbox />)

    expect(
      await screen.findByText(/Du schaltest es in den Einstellungen ein/),
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('button', { name: 'Vorschläge holen' }),
    ).not.toBeInTheDocument()
  })

  it('stay out of the ordinary transaction list', async () => {
    const server = fakeServer()
    render(<TransactionsPage />)

    await screen.findByRole('table', { name: 'Umsätze' })
    expect(server.sent(READ)).toHaveLength(0)
  })

  it('show the progress of a run until it is done', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    let answer = categorySuggestions({ open_count: 1 })
    fakeServer({
      [READ]: () => ({ body: answer }),
      [START]: () => {
        answer = categorySuggestions({ state: 'running', total: 1 })
        return { body: answer }
      },
    })
    render(<TransactionsPage inbox />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Vorschläge holen' }),
    )
    expect(
      await screen.findByText(/0 von 1 Empfängern gefragt/),
    ).toBeInTheDocument()

    answer = FUEL
    await act(() => vi.advanceTimersByTimeAsync(3100))

    expect(
      await screen.findByText('Tankstelle Nord (Umsätze: 2)'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('progressbar')).not.toBeInTheDocument()
  })

  it('cancel a run', async () => {
    let answer = categorySuggestions({ state: 'running', total: 9 })
    const server = fakeServer({
      [READ]: () => ({ body: answer }),
      [CANCEL]: () => {
        answer = categorySuggestions({ state: 'cancelling', total: 9 })
        return { body: answer }
      },
    })
    render(<TransactionsPage inbox />)

    fireEvent.click(await screen.findByRole('button', { name: 'Abbrechen' }))

    expect(await screen.findByText(/Wird abgebrochen/)).toBeInTheDocument()
    expect(server.sent(CANCEL)).toHaveLength(1)
  })

  it('assign all transactions of a payee only after a click', async () => {
    let answer = FUEL
    const server = fakeServer({
      [READ]: () => ({ body: answer }),
      [ASSIGN]: () => {
        answer = categorySuggestions()
        return { body: { changed: 2 } }
      },
    })
    render(<TransactionsPage inbox />)
    const row = await screen.findByRole('listitem', { name: 'Tankstelle Nord' })
    expect(row).toHaveTextContent(/19,90.*Karte Beleg 7/)
    expect(server.sent(ASSIGN)).toHaveLength(0)

    fireEvent.click(
      within(row).getByRole('button', { name: 'Tankstelle Nord zuordnen' }),
    )

    await vi.waitFor(() =>
      expect(
        screen.queryByRole('listitem', { name: 'Tankstelle Nord' }),
      ).not.toBeInTheDocument(),
    )
    expect(server.sent(ASSIGN)).toEqual([
      { transaction_ids: [10, 11], category_id: 4 },
    ])
  })

  it('assign another category that the user chose instead', async () => {
    const server = fakeServer({
      [READ]: () => ({ body: FUEL }),
      [ASSIGN]: () => ({ body: { changed: 2 } }),
    })
    render(<TransactionsPage inbox />)

    const choice = await screen.findByLabelText('Kategorie für Tankstelle Nord')
    await within(choice).findByRole('option', { name: /Miete/ })
    fireEvent.change(choice, { target: { value: '2' } })
    fireEvent.click(
      screen.getByRole('button', { name: 'Tankstelle Nord zuordnen' }),
    )

    await vi.waitFor(() =>
      expect(server.sent(ASSIGN)).toEqual([
        { transaction_ids: [10, 11], category_id: 2 },
      ]),
    )
  })

  it('reject a suggestion', async () => {
    let answer = FUEL
    const server = fakeServer({
      [READ]: () => ({ body: answer }),
      'POST /api/category-suggestions/1/reject': () => {
        answer = categorySuggestions()
        return { body: answer }
      },
      [ASSIGN]: () => ({ body: { changed: 0 } }),
    })
    render(<TransactionsPage inbox />)

    fireEvent.click(
      await screen.findByRole('button', {
        name: 'Vorschlag für Tankstelle Nord verwerfen',
      }),
    )

    await vi.waitFor(() =>
      expect(
        screen.queryByText('Tankstelle Nord (Umsätze: 2)'),
      ).not.toBeInTheDocument(),
    )
    expect(server.sent(ASSIGN)).toHaveLength(0)
  })

  it(
    'start a rule from a suggestion',
    async () => {
      const server = fakeServer({
        [READ]: () => ({ body: FUEL }),
        'POST /api/rules/preview': () => ({
          body: {
            matching_count: 2,
            manual_count: 0,
            changed_count: 0,
            items: [],
          },
        }),
      })
      render(<TransactionsPage inbox />)

      fireEvent.click(
        await screen.findByRole('button', {
          name: 'Regel für Tankstelle Nord anlegen',
        }),
      )

      await screen.findByRole('dialog', { name: 'Neue Regel' }, SLOW)
      await vi.waitFor(() =>
        expect(server.sent('POST /api/rules/preview')[0]).toMatchObject({
          category_id: 4,
          conditions: [
            {
              field: 'counterparty',
              operator: 'equals',
              value: 'Tankstelle Nord',
            },
          ],
        }),
      )
    },
    SLOW.timeout,
  )

  it('show ten at a time and count the rest and the unknown', async () => {
    fakeServer({
      [READ]: () => ({
        body: categorySuggestions({
          unknown_count: 3,
          items: Array.from({ length: 12 }, (_, i) =>
            suggestion(i + 1, `Laden ${i + 1}`),
          ),
        }),
      }),
    })
    render(<TransactionsPage inbox />)

    expect(
      await screen.findByText(/sobald du diese bearbeitet hast: 2/),
    ).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: /^Laden .* zuordnen$/ }))
      .toHaveLength(10)
    expect(screen.getByText(/keinen Hinweis gibt: 3/)).toBeInTheDocument()
  })

  it('explain that Ollama does not run', async () => {
    fakeServer({
      [READ]: () => ({ body: categorySuggestions({ open_count: 1 }) }),
      [START]: () => ({
        status: 502,
        body: { detail: 'local_model_unreachable' },
      }),
    })
    render(<TransactionsPage inbox />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Vorschläge holen' }),
    )

    expect(await screen.findByText(/ollama serve/)).toBeInTheDocument()
  })

  it('explain why a run ended early', async () => {
    fakeServer({
      [READ]: () => ({
        body: categorySuggestions({ problem: 'local_model_timeout' }),
      }),
    })
    render(<TransactionsPage inbox />)

    expect(
      await screen.findByText(/nicht rechtzeitig geantwortet/),
    ).toBeInTheDocument()
  })

  it('refuse an answer of the wrong shape', async () => {
    fakeServer({ [READ]: () => ({ body: { enabled: 'yes' } }) })
    render(<TransactionsPage inbox />)

    expect(
      await screen.findByText('Die Vorschläge konnten nicht geladen werden'),
    ).toBeInTheDocument()
  })
})
