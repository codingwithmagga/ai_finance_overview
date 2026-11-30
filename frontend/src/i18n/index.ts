import { de } from './de'

export type MessageKey = keyof typeof de
/** Every further language has to provide the same keys as German. */
export type Messages = Record<MessageKey, string>

const messages: Messages = de

export function t(key: MessageKey): string {
  return messages[key]
}
