import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { category } from '../test/data'
import CategorySelect from './CategorySelect'

const categories = [
  category(1, 'Einkommen'),
  category(2, 'Gehalt', 1),
  category(3, 'Spende'),
]

function options(value = '', leavesOnly = true) {
  render(
    <CategorySelect
      label="Kategorie"
      categories={categories}
      value={value}
      onChange={() => undefined}
      empty="Bitte wählen"
      leavesOnly={leavesOnly}
    />,
  )
  return within(screen.getByLabelText('Kategorie'))
    .getAllByRole('option')
    .map((option) => option.textContent)
}

describe('category select', () => {
  it('leaves out top-level categories that have subcategories', () => {
    expect(options()).toEqual(['Bitte wählen', 'Einkommen › Gehalt', 'Spende'])
  })

  it('still shows a hidden category that is the current value', () => {
    expect(options('1')).toEqual([
      'Bitte wählen',
      'Einkommen',
      'Einkommen › Gehalt',
      'Spende',
    ])
  })

  it('offers every category without the restriction', () => {
    expect(options('', false)).toEqual([
      'Bitte wählen',
      'Einkommen',
      'Einkommen › Gehalt',
      'Spende',
    ])
  })
})
