import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { fakeServer } from '../test/server'
import CategoriesPage from './CategoriesPage'

const TOKEN = 'a'.repeat(64)
const PLAN = 'GET /api/categories/1/merge?target_id=3'
const MERGE = 'POST /api/categories/1/merge'
const UNDERSTOOD = 'Ich habe verstanden, was sich ändert.'

function plan(changes: Record<string, unknown> = {}) {
  return {
    transactions: 4,
    manual_transactions: 1,
    rules: 2,
    contracts: 1,
    moved_subcategories: ['Garage'],
    joined_subcategories: ['Miete'],
    loses_proof: false,
    token: TOKEN,
    ...changes,
  }
}

async function openMerge(name: string) {
  render(<CategoriesPage />)
  fireEvent.click(
    await screen.findByRole('button', {
      name: `Kategorie ${name} zusammenführen`,
    }),
  )
  return screen.findByRole('dialog', { name: `${name} zusammenführen` })
}

function chooseTarget(dialog: HTMLElement, id: string) {
  fireEvent.change(within(dialog).getByLabelText('Zielkategorie'), {
    target: { value: id },
  })
}

function targetOptions(dialog: HTMLElement) {
  return within(within(dialog).getByLabelText('Zielkategorie'))
    .getAllByRole('option')
    .map((option) => option.textContent)
}

describe('merging categories', () => {
  it('shows what moves and merges only after a confirmation', async () => {
    const server = fakeServer({
      [PLAN]: () => ({ body: plan() }),
      [MERGE]: () => ({ body: { moved_transactions: 4, moved_rules: 2 } }),
    })
    const dialog = await openMerge('Wohnen')
    const confirm = within(dialog).getByRole('button', {
      name: 'Zusammenführen',
    })
    expect(confirm).toBeDisabled()
    // Not itself, not its own subcategories, and no subcategory at all,
    // because its subcategories cannot go below one.
    expect(targetOptions(dialog)).toEqual(['Kategorie wählen', 'Mobilität'])

    chooseTarget(dialog, '3')

    const effects = await within(dialog).findByRole('list', {
      name: 'Das wechselt zur Zielkategorie:',
    })
    expect(effects).toHaveTextContent('Umsätze: 4')
    expect(effects).toHaveTextContent('Davon von Hand zugeordnet: 1')
    expect(effects).toHaveTextContent('Regeln: 2')
    expect(effects).toHaveTextContent('Verträge: 1')
    expect(effects).toHaveTextContent(
      'Unterkategorien, die unter die Zielkategorie wandern: Garage',
    )
    expect(effects).toHaveTextContent(
      'Unterkategorien, die in der gleichnamigen Unterkategorie der Zielkategorie aufgehen: Miete',
    )
    expect(within(dialog).queryByRole('alert')).not.toBeInTheDocument()
    expect(confirm).toBeDisabled()

    fireEvent.click(within(dialog).getByRole('checkbox', { name: UNDERSTOOD }))
    fireEvent.click(confirm)

    expect(
      await screen.findByText(
        'Zusammengeführt. Verschobene Umsätze: 4, Regeln: 2.',
      ),
    ).toBeInTheDocument()
    expect(server.sent(MERGE)).toEqual([{ target_id: 3, token: TOKEN }])
  })

  it('offers subcategories as the target of a category without any', async () => {
    fakeServer()
    const dialog = await openMerge('Miete')

    expect(targetOptions(dialog)).toEqual([
      'Kategorie wählen',
      'Wohnen',
      'Mobilität',
      'Mobilität › Tanken',
    ])
  })

  it('warns when proof would no longer be needed', async () => {
    fakeServer({ [PLAN]: () => ({ body: plan({ loses_proof: true }) }) })
    const dialog = await openMerge('Wohnen')

    chooseTarget(dialog, '3')

    expect(await within(dialog).findByRole('alert')).toHaveTextContent(
      'brauchen danach keinen Beleg mehr',
    )
  })

  it('shows the new consequences when something changed meanwhile', async () => {
    let plans = 0
    const server = fakeServer({
      [PLAN]: () => {
        plans += 1
        return { body: plan({ transactions: plans === 1 ? 4 : 5 }) }
      },
      [MERGE]: () => ({ status: 409, body: { detail: 'category_changed' } }),
    })
    const dialog = await openMerge('Wohnen')
    chooseTarget(dialog, '3')
    fireEvent.click(
      await within(dialog).findByRole('checkbox', { name: UNDERSTOOD }),
    )
    fireEvent.click(
      within(dialog).getByRole('button', { name: 'Zusammenführen' }),
    )

    expect(
      await within(dialog).findByText(/haben sich geändert, seit die Folgen/),
    ).toBeInTheDocument()
    expect(await within(dialog).findByText('Umsätze: 5')).toBeInTheDocument()
    expect(
      within(dialog).getByRole('checkbox', { name: UNDERSTOOD }),
    ).not.toBeChecked()
    expect(server.sent(MERGE)).toHaveLength(1)
  })

  it('names a refused target', async () => {
    fakeServer({
      [PLAN]: () => ({ status: 409, body: { detail: 'invalid_merge_target' } }),
    })
    const dialog = await openMerge('Wohnen')

    chooseTarget(dialog, '3')

    expect(
      await within(dialog).findByText(/Diese Zielkategorie ist nicht möglich/),
    ).toBeInTheDocument()
  })

  it('rejects a preview of the wrong shape', async () => {
    fakeServer({ [PLAN]: () => ({ body: { ...plan(), token: 7 } }) })
    const dialog = await openMerge('Wohnen')

    chooseTarget(dialog, '3')

    await waitFor(() =>
      expect(
        within(dialog).getByText(
          'Kategorien konnten nicht zusammengeführt werden',
        ),
      ).toBeInTheDocument(),
    )
    expect(
      within(dialog).getByRole('button', { name: 'Zusammenführen' }),
    ).toBeDisabled()
  })
})
