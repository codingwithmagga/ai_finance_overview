import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { fakeServer } from '../test/server'
import LocalModelSettings from './LocalModelSettings'

const SAVE = 'PUT /api/local-model'

function save() {
  fireEvent.click(screen.getByRole('button', { name: 'Sprachmodell speichern' }))
}

describe('local model settings', () => {
  it('are off at first and say what the model learns', async () => {
    fakeServer()
    render(<LocalModelSettings />)

    expect(
      await screen.findByRole('switch', { name: 'Vorschläge einschalten' }),
    ).not.toBeChecked()
    expect(screen.getByText(/keine Beträge und Konten/)).toBeInTheDocument()
  })

  it('are saved with the name of the model', async () => {
    const server = fakeServer({
      [SAVE]: ({ body }) => ({ body }),
    })
    render(<LocalModelSettings />)

    fireEvent.click(
      await screen.findByRole('switch', { name: 'Vorschläge einschalten' }),
    )
    fireEvent.change(screen.getByLabelText('Modell'), {
      target: { value: ' erfunden:2b ' },
    })
    save()

    expect(await screen.findByText(/wurden gespeichert/)).toBeInTheDocument()
    expect(server.sent(SAVE)).toEqual([{ enabled: true, model: 'erfunden:2b' }])
  })

  it('explain why a cloud model is refused', async () => {
    fakeServer({
      [SAVE]: () => ({ status: 409, body: { detail: 'local_model_not_local' } }),
    })
    render(<LocalModelSettings />)

    await screen.findByLabelText('Modell')
    save()

    expect(await screen.findByText(/sondern in der Cloud/)).toBeInTheDocument()
  })

  it('refuse an answer of the wrong shape', async () => {
    fakeServer({ 'GET /api/local-model': () => ({ body: { enabled: 1 } }) })
    render(<LocalModelSettings />)

    expect(
      await screen.findByText(/konnten nicht geladen werden/),
    ).toBeInTheDocument()
  })
})
