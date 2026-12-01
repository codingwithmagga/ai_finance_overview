/** Small decoders that check parsed JSON before the app uses it. */

/** Returns the value with its type, or throws. */
export type Decoder<T> = (value: unknown) => T

export type Decoded<D> = D extends Decoder<infer T> ? T : never

export class UnexpectedShape extends Error {
  constructor() {
    // Never quotes the value: it is private data.
    super('Unexpected shape of a response')
  }
}

function check<T>(test: (value: unknown) => value is T): Decoder<T> {
  return (value) => {
    if (!test(value)) throw new UnexpectedShape()
    return value
  }
}

export const text = check((v): v is string => typeof v === 'string')
export const boolean = check((v): v is boolean => typeof v === 'boolean')
export const integer = check((v): v is number => Number.isSafeInteger(v))

export function matching(pattern: RegExp): Decoder<string> {
  return check(
    (v): v is string => typeof v === 'string' && pattern.test(v),
  )
}

export function between(min: number, max: number): Decoder<number> {
  return check(
    (v): v is number =>
      Number.isSafeInteger(v) && (v as number) >= min && (v as number) <= max,
  )
}

export const timestamp = check(
  (v): v is string => typeof v === 'string' && !Number.isNaN(Date.parse(v)),
)

export function oneOf<const T extends string>(values: readonly T[]): Decoder<T> {
  return check((v): v is T => (values as readonly unknown[]).includes(v))
}

export function nullable<T>(inner: Decoder<T>): Decoder<T | null> {
  return (value) => (value === null ? null : inner(value))
}

export function list<T>(item: Decoder<T>): Decoder<T[]> {
  return (value) => {
    if (!Array.isArray(value)) throw new UnexpectedShape()
    return value.map(item)
  }
}

export function object<S extends Record<string, Decoder<unknown>>>(
  shape: S,
): Decoder<{ [K in keyof S]: Decoded<S[K]> }> {
  return (value) => {
    if (typeof value !== 'object' || value === null || Array.isArray(value)) {
      throw new UnexpectedShape()
    }
    const source = value as Record<string, unknown>
    return Object.fromEntries(
      Object.entries(shape).map(([key, decode]) => [key, decode(source[key])]),
    ) as { [K in keyof S]: Decoded<S[K]> }
  }
}
