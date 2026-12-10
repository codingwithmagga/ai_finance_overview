import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { coverage, imported, undoPlan } from '../test/data'
import { choose, file } from '../test/files'
import { fakeServer } from '../test/server'
import ImportPage from './ImportPage'

const PLAN = 'GET /api/imports/7/undo'

async function openUndo() {
  fireEvent.click(
    await screen.findByRole('button', {
      name: /erfunden\.xml.*rückgängig machen/,
    }),
  )
  return within(await screen.findByRole('dialog'))
}

describe('earlier imports', () => {
  it('are listed with account, file, and number of transactions', async () => {
    fakeServer({ 'GET /api/imports': () => ({ body: [imported()] }) })
    render(<ImportPage />)

    expect(
      await screen.findByRole('row', { name: /erfunden\.xml/ }),
    ).toHaveTextContent(/Girokonto \(Test\).*erfunden\.xml.*2026.*3/)
  })

  it('can be undone after showing what that removes', async () => {
    let list = [imported()]
    const server = fakeServer({
      'GET /api/imports': () => ({ body: list }),
      [PLAN]: () => ({ body: undoPlan({ kept: 1 }) }),
      'DELETE /api/imports/7': () => {
        list = []
        return { status: 204 }
      },
    })
    render(<ImportPage />)
    const dialog = await openUndo()

    expect(await dialog.findByText(/Entfernt werden: 3/)).toBeInTheDocument()
    expect(dialog.getByText(/Erhalten bleiben: 1/)).toBeInTheDocument()
    expect(server.sent('DELETE /api/imports/7')).toEqual([])
    fireEvent.click(
      dialog.getByRole('button', { name: 'Import rückgängig machen' }),
    )

    expect(
      await screen.findByText('Noch keine Importe.'),
    ).toBeInTheDocument()
  })

  it('names the contracts that lose their payments', async () => {
    fakeServer({
      'GET /api/imports': () => ({ body: [imported()] }),
      [PLAN]: () => ({
        body: undoPlan({
          unlinked_contracts: [{ id: 4, name: 'Hausrat (Test)' }],
        }),
      }),
    })
    render(<ImportPage />)
    const dialog = await openUndo()

    expect(
      await dialog.findByText(/Diese Verträge verlieren ihre Zahlungen/),
    ).toBeInTheDocument()
    expect(dialog.getByRole('listitem')).toHaveTextContent('Hausrat (Test)')
  })

  it('names the series that lose their documents', async () => {
    fakeServer({
      'GET /api/imports': () => ({ body: [imported()] }),
      [PLAN]: () => ({
        body: undoPlan({
          series_losing_documents: [
            { id: 5, name: 'Streamfabrik', document_count: 2 },
          ],
        }),
      }),
    })
    render(<ImportPage />)
    const dialog = await openUndo()

    expect(
      await dialog.findByText(/ihre verknüpften Dokumente/),
    ).toBeInTheDocument()
    expect(dialog.getByRole('listitem')).toHaveTextContent(
      'Streamfabrik (verknüpfte Dokumente: 2)',
    )
  })

  it('removes the card of a file whose import is undone', async () => {
    let list: unknown[] = []
    fakeServer({
      'GET /api/imports': () => ({ body: list }),
      'POST /api/imports': () => {
        list = [imported()]
        return { status: 201, body: imported() }
      },
      [PLAN]: () => ({ body: undoPlan() }),
      'DELETE /api/imports/7': () => {
        list = []
        return { status: 204 }
      },
    })
    render(<ImportPage />)
    choose(file('erfunden.xml'))
    fireEvent.click(
      await screen.findByRole('button', { name: 'Import bestätigen' }),
    )
    const dialog = await openUndo()
    await dialog.findByText(/Entfernt werden/)
    fireEvent.click(
      dialog.getByRole('button', { name: 'Import rückgängig machen' }),
    )

    await screen.findByText('Noch keine Importe.')
    expect(screen.queryByRole('region', { name: 'erfunden.xml' })).toBeNull()
  })

  it('asks before manual changes are discarded', async () => {
    const server = fakeServer({
      'GET /api/imports': () => ({ body: [imported()] }),
      [PLAN]: () => ({ body: undoPlan({ manual_changes: 2 }) }),
      'DELETE /api/imports/7?discard_manual_changes=true': () => ({
        status: 204,
      }),
    })
    render(<ImportPage />)
    const dialog = await openUndo()
    const undo = dialog.getByRole('button', {
      name: 'Import rückgängig machen',
    })

    const consent = await dialog.findByRole('checkbox', {
      name: /geänderte Umsätze: 2.*verwerfen/,
    })
    expect(undo).toBeDisabled()
    fireEvent.click(consent)
    fireEvent.click(undo)

    await expect
      .poll(() => server.calls.filter((c) => c.method === 'DELETE'))
      .toHaveLength(1)
  })

  it('reports a failed undo with the file and the next step', async () => {
    fakeServer({
      'GET /api/imports': () => ({ body: [imported()] }),
      [PLAN]: () => ({ body: undoPlan() }),
      'DELETE /api/imports/7': () => 'offline',
    })
    render(<ImportPage />)
    const dialog = await openUndo()
    await dialog.findByText(/Entfernt werden/)
    fireEvent.click(
      dialog.getByRole('button', { name: 'Import rückgängig machen' }),
    )

    expect(await dialog.findByRole('alert')).toHaveTextContent(
      /erfunden\.xml.*nicht erreichbar/,
    )
  })

  it('reports that they cannot be loaded and tries again', async () => {
    let failing = true
    fakeServer({
      'GET /api/imports': () => (failing ? 'offline' : { body: [] }),
    })
    render(<ImportPage />)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /nicht erreichbar/,
    )
    failing = false
    fireEvent.click(screen.getByRole('button', { name: 'Erneut laden' }))

    expect(await screen.findByText('Noch keine Importe.')).toBeInTheDocument()
  })
})

describe('accounts', () => {
  it('show the last import, the covered periods, and gaps', async () => {
    fakeServer({
      'GET /api/accounts/coverage': () => ({
        body: [
          coverage({
            last_imported_at: '2026-02-20T12:00:00Z',
            periods: [
              { start: '2026-01-01', end: '2026-01-31' },
              { start: '2026-02-03', end: '2026-02-20' },
            ],
            gaps: [{ start: '2026-02-01', end: '2026-02-02' }],
          }),
          coverage({ account_id: 2 }),
        ],
      }),
    })
    render(<ImportPage />)

    const first = await screen.findByRole('row', { name: /Girokonto/ })
    expect(first).toHaveTextContent(/20\.02\.2026/)
    expect(first).toHaveTextContent('01.01.2026 – 31.01.2026')
    expect(first).toHaveTextContent('03.02.2026 – 20.02.2026')
    expect(screen.getByRole('row', { name: /Karte/ })).toHaveTextContent(
      'Noch nie importiert',
    )
    expect(screen.getByRole('alert')).toHaveTextContent(
      /Girokonto \(Test\).*01\.02\.2026 – 02\.02\.2026.*Exportiere/,
    )
  })
})
