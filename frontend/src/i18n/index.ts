import { de } from './de'

export type MessageKey = keyof typeof de
/** Every further language has to provide the same keys as German. */
export type Messages = Record<MessageKey, string>

const messages: Messages = de

export function t(
  key: MessageKey,
  values: Record<string, string | number> = {},
): string {
  return messages[key].replace(/\{(\w+)\}/g, (placeholder, name: string) =>
    String(values[name] ?? placeholder),
  )
}
