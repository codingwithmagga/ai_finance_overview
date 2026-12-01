import { fireEvent, screen } from '@testing-library/react'

export function file(name: string, content = '<Document/>'): File {
  return new File([content], name, { type: 'text/xml' })
}

export function choose(...files: File[]) {
  fireEvent.change(screen.getByLabelText('Kontoauszugsdateien'), {
    target: { files },
  })
}

/** The card of one file. */
export function card(name: string) {
  return screen.findByRole('region', { name })
}
