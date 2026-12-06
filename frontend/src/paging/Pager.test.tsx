import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import Pager from './Pager'

function renderPager(page: number, pages: number, pageSize = 50) {
  const onPage = vi.fn()
  const onPageSize = vi.fn()
  render(
    <Pager
      page={page}
      pages={pages}
      pageSize={pageSize}
      onPage={onPage}
      onPageSize={onPageSize}
    />,
  )
  return { onPage, onPageSize }
}

function jump(value: string) {
  fireEvent.change(screen.getByLabelText('Gehe zu Seite'), {
    target: { value },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Los' }))
}

describe('pager', () => {
  it('says where the user is', () => {
    renderPager(4, 9)

    expect(screen.getByText('Seite 4 von 9')).toBeInTheDocument()
    expect(
      screen.getByRole('navigation', { name: 'Seitennavigation' }),
    ).toBeInTheDocument()
  })

  it('goes to the first and the last page', () => {
    const { onPage } = renderPager(4, 9)

    fireEvent.click(screen.getByRole('button', { name: 'Erste Seite' }))
    fireEvent.click(screen.getByRole('button', { name: 'Letzte Seite' }))

    expect(onPage.mock.calls).toEqual([[1], [9]])
  })

  it('disables what leads past the boundaries', () => {
    renderPager(1, 1)

    for (const name of [
      'Erste Seite',
      'Vorherige Seite',
      'Nächste Seite',
      'Letzte Seite',
    ]) {
      expect(screen.getByRole('button', { name })).toBeDisabled()
    }
  })

  it('jumps to a page that the user types', () => {
    const { onPage } = renderPager(1, 9)

    jump('7')

    expect(onPage).toHaveBeenCalledWith(7)
  })

  it.each(['0', '10', '2.5', ''])(
    'rejects %j as a page and says which pages exist',
    (value) => {
      const { onPage } = renderPager(1, 9)

      jump(value)

      expect(onPage).not.toHaveBeenCalled()
      expect(screen.getByText('Wähle eine Seite von 1 bis 9.')).toBeVisible()
    },
  )

  it('offers a choice of page sizes', () => {
    const { onPageSize } = renderPager(1, 9)

    const sizes = screen.getByLabelText('Einträge pro Seite')
    expect(sizes).toHaveValue('50')
    expect(
      Array.from(sizes.querySelectorAll('option'), (o) => o.textContent),
    ).toEqual(['5', '10', '25', '50', '100'])

    fireEvent.change(sizes, { target: { value: '100' } })

    expect(onPageSize).toHaveBeenCalledWith(100)
  })
})
