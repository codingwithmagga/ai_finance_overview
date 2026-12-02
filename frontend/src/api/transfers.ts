import { json, request, requestNoContent } from './client'
import { integer, list, object, oneOf, type Decoded } from './schema'
import { item, TRANSFER_SOURCES } from './transactions'

export const CERTAINTIES = ['certain', 'ambiguous', 'unconfirmed'] as const
export const TRANSFER_PAGE_SIZE = 50

const transfer = object({
  id: integer,
  source: oneOf(TRANSFER_SOURCES),
  /** The outgoing side first. */
  transactions: list(item),
})

const transfers = object({ items: list(transfer), total: integer })

const suggestion = object({
  outgoing: item,
  incoming: item,
  certainty: oneOf(CERTAINTIES),
})

const detection = object({ linked: integer, suggestions: list(suggestion) })

export type Transfer = Decoded<typeof transfer>
export type TransferList = Decoded<typeof transfers>
export type Suggestion = Decoded<typeof suggestion>
export type Detection = Decoded<typeof detection>

export function listTransfers(
  page: number,
  signal?: AbortSignal,
): Promise<TransferList> {
  return request(
    `/api/transfers?page=${page}&page_size=${TRANSFER_PAGE_SIZE}`,
    transfers,
    { signal },
  )
}

/** Links the certain pairs and returns what the user has to decide. */
export function detectTransfers(signal?: AbortSignal): Promise<Detection> {
  return request('/api/transfers/detect', detection, json({}, signal))
}

/** A pair, or one transaction whose other account is not imported. */
export function linkTransfer(transactionIds: number[]): Promise<Transfer> {
  return request(
    '/api/transfers',
    transfer,
    json({ transaction_ids: transactionIds }),
  )
}

export function unlinkTransfer(id: number): Promise<void> {
  return requestNoContent(`/api/transfers/${id}`, { method: 'DELETE' })
}

/** Says that two transactions are no transfer; they are not suggested again. */
export function rejectPair(transactionIds: number[]): Promise<void> {
  return requestNoContent('/api/transfers/rejections', {
    ...json({ transaction_ids: transactionIds }),
  })
}
