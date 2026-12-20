import { render, screen } from '@testing-library/react'
import { lazy } from 'react'
import { describe, expect, it, vi } from 'vitest'

import AreaFrame from './AreaFrame'

function Loaded() {
  return <h1>Geladener Bereich</h1>
}

describe('area frame', () => {
  it('says that the area is loading until its code is there', async () => {
    let finish: (module: { default: typeof Loaded }) => void = () => {}
    const Area = lazy(
      () =>
        new Promise<{ default: typeof Loaded }>((resolve) => {
          finish = resolve
        }),
    )
    render(
      <AreaFrame>
        <Area />
      </AreaFrame>,
    )

    expect(await screen.findByRole('status')).toHaveTextContent(
      'Bereich wird geladen …',
    )
    finish({ default: Loaded })
    expect(
      await screen.findByRole('heading', { name: 'Geladener Bereich' }),
    ).toBeInTheDocument()
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('says how to recover when the code of an area cannot be loaded', async () => {
    // React reports the caught error on the console; keep the output clean.
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const Area = lazy(() => Promise.reject(new Error('chunk missing')))
    render(
      <AreaFrame>
        <Area />
      </AreaFrame>,
    )

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /Dieser Bereich konnte nicht geladen werden\..*Seite neu/,
    )
  })
})
