import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { priceSettings } from '../test/data'
import { fakeServer } from '../test/server'
import PriceSettings from './PriceSettings'

const READ = 'GET /api/securities/prices'
const SAVE = 'PUT /api/securities/prices'
const DELETE = 'DELETE /api/securities/prices/key'
const KEY = 'invented-key'
const ON = priceSettings({ enabled: true, daily: true, key_stored: true })

function save() {
  fireEvent.click(screen.getByRole('button', { name: 'Kursabruf speichern' }))
}

describe('price settings', () => {
  it('are off at first and say what would be sent', async () => {
    fakeServer()
    render(<PriceSettings />)

    expect(await screen.findByText(/Es wird nichts übertragen/)).toBeInTheDocument()
    expect(screen.getByText(/nur die ISINs/)).toBeInTheDocument()
    expect(
      screen.getByRole('switch', { name: 'Kursabruf einschalten' }),
    ).not.toBeChecked()
    expect(screen.getByRole('switch', { name: /Einmal täglich/ })).toBeDisabled()
  })

  it('are switched on with a key that is cleared from the form', async () => {
    const server = fakeServer({ [SAVE]: () => ({ body: ON }) })
    render(<PriceSettings />)

    fireEvent.click(
      await screen.findByRole('switch', { name: 'Kursabruf einschalten' }),
    )
    fireEvent.click(screen.getByRole('switch', { name: /Einmal täglich/ }))
    fireEvent.change(screen.getByLabelText('API-Schlüssel'), {
      target: { value: ` ${KEY} ` },
    })
    save()

    expect(await screen.findByText(/wurden gespeichert/)).toBeInTheDocument()
    expect(server.sent(SAVE)).toEqual([{ enabled: true, daily: true, key: KEY }])
    expect(screen.getByLabelText('API-Schlüssel')).toHaveValue('')
    expect(screen.getByText(/Ein Schlüssel ist gespeichert/)).toBeInTheDocument()
  })

  it('keep the stored key when none is typed', async () => {
    const server = fakeServer({
      [READ]: () => ({ body: ON }),
      [SAVE]: () => ({ body: ON }),
    })
    render(<PriceSettings />)

    await screen.findByRole('button', { name: 'Schlüssel entfernen' })
    save()

    expect(await screen.findByText(/wurden gespeichert/)).toBeInTheDocument()
    expect(server.sent(SAVE)).toEqual([{ enabled: true, daily: true }])
  })

  it('explain that a key is missing', async () => {
    fakeServer({
      [SAVE]: () => ({ status: 409, body: { detail: 'prices_key_missing' } }),
    })
    render(<PriceSettings />)

    fireEvent.click(
      await screen.findByRole('switch', { name: 'Kursabruf einschalten' }),
    )
    save()

    expect(await screen.findByText(/kein Schlüssel für den Kursabruf/)).toBeInTheDocument()
  })

  it('switch the connection off when the key is removed', async () => {
    fakeServer({
      [READ]: () => ({ body: ON }),
      [DELETE]: () => ({ body: priceSettings({ daily: true }) }),
    })
    render(<PriceSettings />)

    fireEvent.click(
      await screen.findByRole('button', { name: 'Schlüssel entfernen' }),
    )

    expect(await screen.findByText(/Schlüssel wurde entfernt/)).toBeInTheDocument()
    expect(
      screen.getByRole('switch', { name: 'Kursabruf einschalten' }),
    ).not.toBeChecked()
  })

  it('refuse an answer of the wrong shape', async () => {
    fakeServer({ [READ]: () => ({ body: { enabled: 'yes' } }) })
    render(<PriceSettings />)

    expect(await screen.findByText(/konnten nicht geladen werden/)).toBeInTheDocument()
  })
})
