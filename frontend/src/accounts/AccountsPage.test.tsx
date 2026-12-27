import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { fakeServer } from '../test/server'
import AccountsPage from './AccountsPage'
import { canChangeType } from './types'

const LIST = 'GET /api/accounts/summary'
const PLAN = 'GET /api/accounts/3/deletion'
const DELETE = 'DELETE /api/accounts/3'
const TOKEN = 'a'.repeat(64)

function summary(changes: Record<string, unknown> = {}) {
  return {
    id: 3,
    name: 'Giro (Test)',
    type: 'checking',
    import_count: 2,
    transaction_count: 14,
    ...changes,
  }
}

function plan(changes: Record<string, unknown> = {}) {
  return {
    imports: 2,
    transactions: 14,
    manual_changes: 3,
    transfers: 1,
    series: 2,
    unlinked_contracts: [{ id: 8, name: 'Erfundener Vertrag' }],
    document_links: 4,
    series_losing_documents: [],
    has_terms: false,
    token: TOKEN,
    ...changes,
  }
}

function deletions(calls: { method: string; path: string }[]) {
  return calls.filter((c) => c.method === 'DELETE').map((c) => c.path)
}

async function open(name: string) {
  fireEvent.click(await screen.findByRole('button', { name }))
  return within(screen.getByRole('dialog'))
}

describe('accounts page', () => {
  it('lists every account with its imports and transactions', async () => {
    fakeServer({
      [LIST]: () => ({
        body: [
          summary(),
          summary({
            id: 4,
            name: 'Depot (Test)',
            type: 'securities',
            import_count: 0,
            transaction_count: 0,
          }),
        ],
      }),
    })
    render(<AccountsPage />)

    const row = await screen.findByRole('row', { name: /Giro \(Test\)/ })
    expect(row).toHaveTextContent(/Girokonto.*2.*14/)
    expect(
      screen.getByRole('row', { name: /Depot \(Test\)/ }),
    ).toHaveTextContent(/Depot.*0.*0/)
  })

  it('creates an account and lists it', async () => {
    let created = false
    const server = fakeServer({
      [LIST]: () => ({
        body: created
          ? [
              summary({
                name: 'Tagesgeld (Test)',
                type: 'savings',
                import_count: 0,
                transaction_count: 0,
              }),
            ]
          : [],
      }),
      'POST /api/accounts': () => {
        created = true
        return {
          status: 201,
          body: { id: 3, name: 'Tagesgeld (Test)', type: 'savings' },
        }
      },
    })
    render(<AccountsPage />)

    await screen.findByText('Noch keine Konten.')
    const dialog = await open('Konto anlegen')
    fireEvent.change(dialog.getByLabelText(/Name/), {
      target: { value: ' Tagesgeld (Test) ' },
    })
    fireEvent.change(dialog.getByLabelText('Art'), {
      target: { value: 'savings' },
    })
    fireEvent.click(dialog.getByRole('button', { name: 'Konto anlegen' }))

    expect(
      await screen.findByRole('row', { name: /Tagesgeld.*Tagesgeldkonto/ }),
    ).toBeInTheDocument()
    expect(server.sent('POST /api/accounts')).toEqual([
      { name: 'Tagesgeld (Test)', type: 'savings' },
    ])
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('reports a failed creation and keeps the dialog open', async () => {
    fakeServer({
      [LIST]: () => ({ body: [] }),
      'POST /api/accounts': () => ({ status: 500, body: {} }),
    })
    render(<AccountsPage />)

    const dialog = await open('Konto anlegen')
    fireEvent.change(dialog.getByLabelText(/Name/), {
      target: { value: 'Tagesgeld (Test)' },
    })
    fireEvent.click(dialog.getByRole('button', { name: 'Konto anlegen' }))

    expect(await dialog.findByRole('alert')).toBeInTheDocument()
  })

  it('renames an account and changes its type', async () => {
    let saved = false
    const server = fakeServer({
      [LIST]: () => ({
        body: [
          saved
            ? summary({ name: 'Bausparen', type: 'building_savings' })
            : summary(),
        ],
      }),
      'PATCH /api/accounts/3': () => {
        saved = true
        return { body: { id: 3, name: 'Bausparen', type: 'building_savings' } }
      },
    })
    render(<AccountsPage />)

    const dialog = await open('Giro (Test) bearbeiten')
    fireEvent.change(dialog.getByLabelText(/Name/), {
      target: { value: ' Bausparen ' },
    })
    fireEvent.change(dialog.getByLabelText('Art'), {
      target: { value: 'building_savings' },
    })
    fireEvent.click(dialog.getByRole('button', { name: 'Speichern' }))

    expect(
      await screen.findByRole('row', { name: /Bausparen.*Bausparvertrag/ }),
    ).toBeInTheDocument()
    expect(server.sent('PATCH /api/accounts/3')).toEqual([
      { name: 'Bausparen', type: 'building_savings' },
    ])
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('offers only the types that fit the transactions', async () => {
    fakeServer({ [LIST]: () => ({ body: [summary()] }) })
    render(<AccountsPage />)

    const dialog = await open('Giro (Test) bearbeiten')

    const options = dialog.getAllByRole('option') as HTMLOptionElement[]
    expect(options.filter((o) => o.disabled).map((o) => o.value)).toEqual([
      'credit_card',
      'securities',
    ])
    expect(
      dialog.getByText(/nur, solange das Konto keine Umsätze/),
    ).toBeInTheDocument()
  })

  it('warns that leaving building savings removes the terms', async () => {
    fakeServer({
      [LIST]: () => ({ body: [summary({ type: 'building_savings' })] }),
    })
    render(<AccountsPage />)

    const dialog = await open('Giro (Test) bearbeiten')
    expect(dialog.queryByText(/Vertragsdaten/)).not.toBeInTheDocument()
    fireEvent.change(dialog.getByLabelText('Art'), {
      target: { value: 'settlement' },
    })

    expect(dialog.getByText(/Vertragsdaten.*entfernt/)).toBeInTheDocument()
  })

  it('reports a refused change and keeps the dialog open', async () => {
    fakeServer({
      [LIST]: () => ({ body: [summary()] }),
      'PATCH /api/accounts/3': () => ({
        status: 409,
        body: { detail: 'account_type_locked' },
      }),
    })
    render(<AccountsPage />)

    const dialog = await open('Giro (Test) bearbeiten')
    fireEvent.click(dialog.getByRole('button', { name: 'Speichern' }))

    expect(
      await dialog.findByText(/passt nicht zu den Umsätzen/),
    ).toBeInTheDocument()
  })

  it('shows what goes with an account and deletes it only when confirmed', async () => {
    let deleted = false
    const server = fakeServer({
      [LIST]: () => ({ body: deleted ? [] : [summary()] }),
      [PLAN]: () => ({ body: plan() }),
      [DELETE]: () => {
        deleted = true
        return { status: 204 }
      },
    })
    render(<AccountsPage />)

    const dialog = await open('Giro (Test) löschen')
    const effects = await dialog.findByRole('list', {
      name: 'Mit dem Konto wird gelöscht:',
    })
    expect(effects).toHaveTextContent('Importe: 2')
    expect(effects).toHaveTextContent('Umsätze: 14')
    expect(effects).toHaveTextContent('Davon von Hand geändert: 3')
    expect(effects).toHaveTextContent('Gegenseite verlieren: 1')
    expect(effects).toHaveTextContent('Serien, die Zahlungen verlieren: 2')
    expect(effects).toHaveTextContent('Verknüpfte Dokumente: 4')
    expect(dialog.getByRole('alert')).toHaveTextContent('Erfundener Vertrag')
    expect(dialog.getByText(/nicht rückgängig machen/)).toBeInTheDocument()
    const confirm = dialog.getByRole('button', { name: 'Endgültig löschen' })
    expect(confirm).toBeDisabled()

    fireEvent.click(dialog.getByRole('checkbox', { name: /endgültig ist/ }))
    fireEvent.click(confirm)

    expect(await screen.findByText('Noch keine Konten.')).toBeInTheDocument()
    expect(deletions(server.calls)).toEqual([`/api/accounts/3?token=${TOKEN}`])
  })

  it('cancelling deletes nothing', async () => {
    const server = fakeServer({
      [LIST]: () => ({ body: [summary()] }),
      [PLAN]: () => ({ body: plan() }),
    })
    render(<AccountsPage />)

    const dialog = await open('Giro (Test) löschen')
    await dialog.findByRole('list', { name: 'Mit dem Konto wird gelöscht:' })
    fireEvent.click(dialog.getByRole('button', { name: 'Abbrechen' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(deletions(server.calls)).toEqual([])
  })

  it('shows the new effects when the account changed after they were shown', async () => {
    let plans = 0
    fakeServer({
      [LIST]: () => ({ body: [summary()] }),
      [PLAN]: () => {
        plans += 1
        return { body: plan({ transactions: plans === 1 ? 14 : 20 }) }
      },
      [DELETE]: () => ({ status: 409, body: { detail: 'account_changed' } }),
    })
    render(<AccountsPage />)

    const dialog = await open('Giro (Test) löschen')
    await dialog.findByText('Umsätze: 14')
    fireEvent.click(dialog.getByRole('checkbox', { name: /endgültig ist/ }))
    fireEvent.click(dialog.getByRole('button', { name: 'Endgültig löschen' }))

    expect(await dialog.findByText('Umsätze: 20')).toBeInTheDocument()
    expect(dialog.getByText(/hat sich geändert/)).toBeInTheDocument()
    expect(
      dialog.getByRole('checkbox', { name: /endgültig ist/ }),
    ).not.toBeChecked()
    expect(
      dialog.getByRole('button', { name: 'Endgültig löschen' }),
    ).toBeDisabled()
  })

  it('refuses a deletion plan of the wrong shape', async () => {
    fakeServer({
      [LIST]: () => ({ body: [summary()] }),
      [PLAN]: () => ({ body: plan({ token: 'not a token' }) }),
    })
    render(<AccountsPage />)

    const dialog = await open('Giro (Test) löschen')

    expect(await dialog.findByText(/nicht gelöscht werden/)).toBeInTheDocument()
    expect(
      dialog.getByRole('button', { name: 'Endgültig löschen' }),
    ).toBeDisabled()
  })
})

describe('type changes', () => {
  it('are free among types whose transactions mean the same', () => {
    expect(canChangeType('checking', 'building_savings', true)).toBe(true)
    expect(canChangeType('building_savings', 'settlement', true)).toBe(true)
    expect(canChangeType('checking', 'savings', true)).toBe(true)
    expect(canChangeType('checking', 'credit_card', true)).toBe(false)
    expect(canChangeType('securities', 'checking', true)).toBe(false)
    expect(canChangeType('securities', 'credit_card', false)).toBe(true)
    expect(canChangeType('credit_card', 'credit_card', true)).toBe(true)
  })
})
