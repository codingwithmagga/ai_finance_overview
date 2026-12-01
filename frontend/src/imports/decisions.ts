import type { Decision, PreviewEntry } from '../api/imports'

/** An answer about one uncertain entry, and what was offered when it was given. */
export interface Choice {
  offered: string
  sameAs: number | null
}

export type Choices = Record<number, Choice>

export function offered(entry: PreviewEntry): string {
  return entry.candidates.map((candidate) => candidate.id).join(',')
}

/**
 * The decisions that still answer the preview: an entry whose candidates have
 * changed since is open again.
 */
export function validDecisions(
  entries: PreviewEntry[],
  choices: Choices,
): Decision[] {
  return entries.flatMap((entry) => {
    const choice = choices[entry.position]
    if (entry.classification !== 'uncertain' || !choice) return []
    if (choice.offered !== offered(entry)) return []
    return [{ position: entry.position, same_as: choice.sameAs }]
  })
}
