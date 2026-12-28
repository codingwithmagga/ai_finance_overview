import { json, request } from './client'
import {
  boolean,
  integer,
  list,
  nullable,
  object,
  oneOf,
  text,
  type Decoded,
} from './schema'
import { item } from './transactions'

export const MAX_MODEL_NAME_LENGTH = 100

/** Why a run ended early. */
export const RUN_PROBLEMS = [
  'local_model_unreachable',
  'local_model_timeout',
  'local_model_not_installed',
  'local_model_not_local',
  'local_model_unexpected_status',
  'local_model_invalid_response',
  'local_model_failed',
] as const

const settings = object({ enabled: boolean, model: text })

export type ModelSettings = Decoded<typeof settings>

const suggestion = object({
  id: integer,
  category_id: integer,
  transaction_ids: list(integer),
  /** The newest transactions, to judge the suggestion by. */
  examples: list(item),
})

export type CategorySuggestion = Decoded<typeof suggestion>

const suggestions = object({
  enabled: boolean,
  state: oneOf(['idle', 'running', 'cancelling']),
  /** Payees asked in the current or last run. */
  done: integer,
  total: integer,
  problem: nullable(oneOf(RUN_PROBLEMS)),
  /** Payees that were not asked yet. */
  open_count: integer,
  /** Payees for which the model saw no hint. */
  unknown_count: integer,
  items: list(suggestion),
})

export type CategorySuggestions = Decoded<typeof suggestions>

export function getModelSettings(signal?: AbortSignal): Promise<ModelSettings> {
  return request('/api/local-model', settings, { signal })
}

export function saveModelSettings(
  change: ModelSettings,
): Promise<ModelSettings> {
  return request('/api/local-model', settings, {
    ...json(change),
    method: 'PUT',
  })
}

export function getCategorySuggestions(
  signal?: AbortSignal,
): Promise<CategorySuggestions> {
  return request('/api/category-suggestions', suggestions, { signal })
}

export function startSuggestionRun(): Promise<CategorySuggestions> {
  return request('/api/category-suggestions/run', suggestions, {
    method: 'POST',
  })
}

export function cancelSuggestionRun(): Promise<CategorySuggestions> {
  return request('/api/category-suggestions/run', suggestions, {
    method: 'DELETE',
  })
}

export function rejectCategorySuggestion(
  id: number,
): Promise<CategorySuggestions> {
  return request(`/api/category-suggestions/${id}/reject`, suggestions, {
    method: 'POST',
  })
}
