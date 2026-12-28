import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import LinearProgress from '@mui/material/LinearProgress'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useState } from 'react'

import type { Account } from '../api/accounts'
import type { Category } from '../api/categories'
import {
  cancelSuggestionRun,
  getCategorySuggestions,
  rejectCategorySuggestion,
  startSuggestionRun,
  type CategorySuggestion,
} from '../api/categorySuggestions'
import { ApiError } from '../api/client'
import { setCategories, type TransactionItem } from '../api/transactions'
import { formatDate, formatMoney } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { ruleFrom } from '../transactions/ruleStart'
import { useRequest } from '../useRequest'
import CategorySelect from './CategorySelect'
import RuleDialog, { type RuleStart } from './RuleDialog'

const POLL_MILLISECONDS = 3000
// Confirmed ones disappear and make room for the next.
const SHOWN = 10

interface Props {
  accounts: Account[]
  categories: Category[]
  /** Changes when transactions were categorized elsewhere. */
  revision: number
  /** Transactions got a category here. */
  onChanged: () => void
}

/** What a local language model suggests for transactions without a category. */
export default function CategorySuggestions({
  accounts,
  categories,
  revision,
  onChanged,
}: Props) {
  const [polled, setPolled] = useState(0)
  const reload = () => setPolled((p) => p + 1)
  const loaded = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        void polled
        return getCategorySuggestions(signal)
      },
      [revision, polled],
    ),
  )
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [rule, setRule] = useState<RuleStart | null>(null)
  const value = loaded.value
  const active = value !== undefined && value.state !== 'idle'

  useEffect(() => {
    if (!active || loaded.loading) return
    const timer = setTimeout(() => setPolled((p) => p + 1), POLL_MILLISECONDS)
    return () => clearTimeout(timer)
  }, [active, loaded.loading, polled])

  async function run(action: () => Promise<unknown>, after = reload) {
    setBusy(true)
    setError(null)
    try {
      await action()
      after()
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Stack
      spacing={2}
      component="section"
      aria-labelledby="category-suggestions-heading"
    >
      <Typography
        id="category-suggestions-heading"
        variant="h6"
        component="h2"
      >
        {t('categorySuggestions.heading')}
      </Typography>
      {loaded.error ? (
        <ErrorAlert
          subject={t('categorySuggestions.loadFailed')}
          error={loaded.error}
        />
      ) : null}
      {!value && loaded.loading && (
        <CircularProgress
          size={20}
          aria-label={t('categorySuggestions.heading')}
        />
      )}
      {value && !value.enabled && (
        <Typography variant="body2" color="text.secondary">
          {t('categorySuggestions.off')}
        </Typography>
      )}
      {value?.enabled && (
        <>
          <Typography variant="body2" color="text.secondary">
            {t('categorySuggestions.hint')}
          </Typography>
          {active ? (
            <Stack spacing={1}>
              <Typography role="status">
                {value.state === 'cancelling'
                  ? t('categorySuggestions.cancelling')
                  : t('categorySuggestions.progress', {
                      done: value.done,
                      total: value.total,
                    })}
              </Typography>
              <LinearProgress
                variant="determinate"
                aria-label={t('categorySuggestions.progress.label')}
                value={value.total ? (100 * value.done) / value.total : 0}
              />
              <Button
                disabled={busy || value.state === 'cancelling'}
                onClick={() => void run(cancelSuggestionRun)}
                sx={{ alignSelf: 'flex-start' }}
              >
                {t('categorySuggestions.cancel')}
              </Button>
            </Stack>
          ) : (
            <Stack
              direction="row"
              spacing={2}
              useFlexGap
              sx={{ alignItems: 'center', flexWrap: 'wrap' }}
            >
              <Button
                variant="outlined"
                disabled={busy}
                onClick={() => void run(startSuggestionRun)}
              >
                {t('categorySuggestions.start')}
              </Button>
              <Typography variant="body2">
                {t('categorySuggestions.open', { count: value.open_count })}
              </Typography>
            </Stack>
          )}
          {value.problem && (
            <ErrorAlert
              subject={t('categorySuggestions.stopped')}
              error={new ApiError({ kind: 'refused', code: value.problem })}
              severity="warning"
            />
          )}
          {error ? (
            <ErrorAlert
              subject={t('categorySuggestions.failed')}
              error={error}
            />
          ) : null}
          {value.unknown_count > 0 && (
            <Alert severity="info">
              {t('categorySuggestions.unknown', { count: value.unknown_count })}
            </Alert>
          )}
          {value.items.length > 0 && (
            <Stack
              component="ul"
              spacing={2}
              aria-label={t('categorySuggestions.heading')}
              sx={{ pl: 0, m: 0, listStyle: 'none' }}
            >
              {value.items.slice(0, SHOWN).map((suggestion) => (
                <SuggestionRow
                  key={suggestion.id}
                  suggestion={suggestion}
                  categories={categories}
                  busy={busy}
                  onAssign={(categoryId) =>
                    void run(
                      () =>
                        setCategories(suggestion.transaction_ids, categoryId),
                      onChanged,
                    )
                  }
                  onRule={setRule}
                  onReject={() =>
                    void run(() => rejectCategorySuggestion(suggestion.id))
                  }
                />
              ))}
            </Stack>
          )}
          {value.items.length > SHOWN && (
            <Typography variant="body2">
              {t('categorySuggestions.more', {
                count: value.items.length - SHOWN,
              })}
            </Typography>
          )}
        </>
      )}
      {rule && (
        <RuleDialog
          categories={categories}
          accounts={accounts}
          rule={null}
          start={rule}
          onClose={() => setRule(null)}
          onSaved={() => {
            setRule(null)
            onChanged()
          }}
        />
      )}
    </Stack>
  )
}

function SuggestionRow({
  suggestion,
  categories,
  busy,
  onAssign,
  onRule,
  onReject,
}: {
  suggestion: CategorySuggestion
  categories: Category[]
  busy: boolean
  onAssign: (categoryId: number) => void
  onRule: (start: RuleStart) => void
  onReject: () => void
}) {
  // The user may choose another category than the suggested one.
  const [chosen, setChosen] = useState(String(suggestion.category_id))
  const newest = suggestion.examples[0]
  const purposeLine = newest?.purpose?.split('\n')[0]
  const name =
    newest?.merchant ??
    (newest?.counterparty_name || purposeLine) ??
    t('tx.details.unnamed')
  const conditions = newest
    ? ruleFrom({
        counterpartyName: newest.counterparty_name,
        purposeLine,
        merchant: newest.merchant,
      })
    : []

  return (
    <Stack component="li" spacing={1} aria-label={name}>
      <Typography sx={{ overflowWrap: 'anywhere' }}>
        {t('categorySuggestions.payee', {
          name,
          count: suggestion.transaction_ids.length,
        })}
      </Typography>
      {suggestion.examples.map((example) => (
        <Typography
          key={example.id}
          variant="body2"
          color="text.secondary"
          sx={{ overflowWrap: 'anywhere' }}
        >
          {describe(example)}
        </Typography>
      ))}
      <Stack
        direction={{ xs: 'column', md: 'row' }}
        spacing={1}
        sx={{ alignItems: { md: 'center' } }}
      >
        <CategorySelect
          leavesOnly
          size="small"
          label={t('categorySuggestions.category', { name })}
          categories={categories}
          value={chosen}
          onChange={setChosen}
        />
        <Button
          variant="contained"
          size="small"
          disabled={busy}
          aria-label={t('categorySuggestions.assign.label', { name })}
          onClick={() => onAssign(Number(chosen))}
          sx={{ flexShrink: 0 }}
        >
          {t('categorySuggestions.assign')}
        </Button>
        {conditions.length > 0 && (
          <Button
            size="small"
            disabled={busy}
            aria-label={t('categorySuggestions.rule.label', { name })}
            onClick={() => onRule({ categoryId: chosen, conditions })}
            sx={{ flexShrink: 0 }}
          >
            {t('categorySuggestions.rule')}
          </Button>
        )}
        <Button
          size="small"
          disabled={busy}
          aria-label={t('categorySuggestions.reject.label', { name })}
          onClick={onReject}
          sx={{ flexShrink: 0 }}
        >
          {t('categorySuggestions.reject')}
        </Button>
      </Stack>
    </Stack>
  )
}

function describe(item: TransactionItem): string {
  return [
    item.booking_date && formatDate(item.booking_date),
    formatMoney(item.amount_minor, item.currency, item.currency_exponent),
    item.purpose?.replace(/\s+/g, ' '),
  ]
    .filter(Boolean)
    .join(' · ')
}
