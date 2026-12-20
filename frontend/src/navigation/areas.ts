import type { MessageKey } from '../i18n'

export type Area =
  'dashboard' |
  'categoryReport' |
  'transactions' |
  'inbox' |
  'transfers' |
  'recurring' |
  'contracts' |
  'proof' |
  'securities' |
  'buildingSavings' |
  'accounts' |
  'categories' |
  'import' |
  'backup' |
  'settings'

export interface AreaGroup {
  /** Groups without a label stand on their own, like the start page. */
  label?: MessageKey
  areas: readonly { area: Area; label: MessageKey }[]
}

export const AREA_GROUPS: readonly AreaGroup[] = [
  { areas: [{ area: 'dashboard', label: 'nav.dashboard' }] },
  {
    label: 'nav.group.money',
    areas: [
      { area: 'transactions', label: 'nav.transactions' },
      { area: 'categoryReport', label: 'nav.categoryReport' },
      { area: 'inbox', label: 'nav.inbox' },
      { area: 'transfers', label: 'nav.transfers' },
    ],
  },
  {
    label: 'nav.group.commitments',
    areas: [
      { area: 'recurring', label: 'nav.recurring' },
      { area: 'contracts', label: 'nav.contracts' },
      { area: 'proof', label: 'nav.proof' },
    ],
  },
  {
    label: 'nav.group.assets',
    areas: [
      { area: 'securities', label: 'nav.securities' },
      { area: 'buildingSavings', label: 'nav.buildingSavings' },
    ],
  },
  {
    label: 'nav.group.admin',
    areas: [
      { area: 'accounts', label: 'nav.accounts' },
      { area: 'categories', label: 'nav.categories' },
      { area: 'import', label: 'nav.import' },
      { area: 'backup', label: 'nav.backup' },
      { area: 'settings', label: 'nav.settings' },
    ],
  },
]
