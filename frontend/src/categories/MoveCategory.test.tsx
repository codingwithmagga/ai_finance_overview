import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { categories, category } from '../test/data'
import { fakeServer } from '../test/server'
import CategoriesPage from './CategoriesPage'

const LIST = 'GET /api/categories'

async function openMove(name: string) {
  render(<CategoriesPage />)
  fireEvent.click(
    await screen.findByRole('button', { name: `Kategorie ${name} verschieben` }),
  )
  return screen.findByRole('dialog', { name: `${name} verschieben` })
}

function choose(dialog: HTMLElement, value: string) {
  fireEvent.change(within(dialog).getByLabelText('Neuer Platz'), {
    target: { value },
  })
}

function places(dialog: HTMLElement) {
  return within(within(dialog).getByLabelText('Neuer Platz'))
    .getAllByRole('option')
    .map((option) => option.textContent)
}

function confirmButton(dialog: HTMLElement) {
  return within(dialog).getByRole('button', { name: 'Verschieben' })
}

function row(name: string) {
  const found = screen
    .getByRole('button', { name: `Kategorie ${name} verschieben` })
    .closest('li')
  if (!found) throw new Error('no row')
  return found
}

describe('moving categories', () => {
  it('moves a subcategory below another category', async () => {
    const server = fakeServer({
      'POST /api/categories/2/move': () => ({ body: category(2, 'Miete', 3) }),
    })
    const dialog = await openMove('Miete')
    expect(places(dialog)).toEqual([
      'Platz wählen',
      'Oberste Ebene',
      'Unter Mobilität',
    ])
    expect(confirmButton(dialog)).toBeDisabled()

    choose(dialog, '3')
    fireEvent.click(confirmButton(dialog))

    expect(
      await screen.findByText('Miete ist verschoben.'),
    ).toBeInTheDocument()
    expect(server.sent('POST /api/categories/2/move')).toEqual([
      { parent_id: 3 },
    ])
  })

  it('moves a subcategory to the top level', async () => {
    const server = fakeServer({
      'POST /api/categories/2/move': () => ({ body: category(2, 'Miete') }),
    })
    const dialog = await openMove('Miete')

    choose(dialog, 'top')
    fireEvent.click(confirmButton(dialog))

    await waitFor(() =>
      expect(server.sent('POST /api/categories/2/move')).toEqual([
        { parent_id: null },
      ]),
    )
  })

  it('names the subcategories that move along', async () => {
    fakeServer()
    const dialog = await openMove('Wohnen')
    expect(places(dialog)).toEqual(['Platz wählen', 'Unter Mobilität'])

    choose(dialog, '3')

    expect(dialog).toHaveTextContent(
      'Diese Unterkategorien ziehen mit um und stehen danach neben Wohnen unter Mobilität: Miete',
    )
  })

  it('warns when a proof is no longer needed', async () => {
    fakeServer({
      [LIST]: () => ({
        body: categories.map((c) => ({ ...c, needs_proof: c.id === 1 })),
      }),
    })
    const dialog = await openMove('Miete')
    expect(dialog).not.toHaveTextContent('keinen Beleg mehr')

    choose(dialog, '3')

    expect(dialog).toHaveTextContent(
      'Umsätze in diesen Kategorien brauchen danach keinen Beleg mehr: Miete',
    )
  })

  it('stays open and names a refused move', async () => {
    fakeServer({
      'POST /api/categories/2/move': () => ({
        status: 409,
        body: { detail: 'category_name_taken' },
      }),
    })
    const dialog = await openMove('Miete')
    choose(dialog, '3')
    fireEvent.click(confirmButton(dialog))

    expect(
      await within(dialog).findByText(/schon eine Kategorie mit diesem Namen/),
    ).toBeInTheDocument()
  })

  it('asks before it moves a category dropped on another one', async () => {
    const server = fakeServer()
    render(<CategoriesPage />)
    await screen.findByRole('list', { name: 'Kategorien und Unterkategorien' })

    // Dropped on a subcategory, it goes below that one's parent.
    fireEvent.dragStart(row('Miete'))
    // A browser drops only where both events are taken; fireEvent says false
    // when the default was prevented.
    expect(fireEvent.dragEnter(row('Tanken'))).toBe(false)
    expect(fireEvent.dragOver(row('Tanken'))).toBe(false)
    fireEvent.drop(row('Tanken'))

    const dialog = await screen.findByRole('dialog', {
      name: 'Miete verschieben',
    })
    expect(within(dialog).getByLabelText('Neuer Platz')).toHaveValue('3')
    expect(confirmButton(dialog)).toBeEnabled()
    expect(server.calls.some((c) => c.path.endsWith('/move'))).toBe(false)
  })

  it('takes no drop where the category already is', async () => {
    fakeServer()
    render(<CategoriesPage />)
    await screen.findByRole('list', { name: 'Kategorien und Unterkategorien' })

    fireEvent.dragStart(row('Miete'))
    expect(fireEvent.dragEnter(row('Wohnen'))).toBe(true)
    expect(fireEvent.dragOver(row('Wohnen'))).toBe(true)
    fireEvent.drop(row('Wohnen'))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})
