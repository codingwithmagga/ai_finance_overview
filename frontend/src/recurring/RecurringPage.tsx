import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import { listCategories } from '../api/categories'
import {
  confirmSeries,
  detectRecurring,
  forgetSeries,
  mergeSeries,
  rejectSuggestion,
  setEnded,
  type Series,
} from '../api/recurring'
import ContractDialog from '../contracts/ContractDialog'
import { formatMoney } from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import CollapsibleSection from '../CollapsibleSection'
import { seriesName } from './names'
import SeriesCard from './SeriesCard'

const ids = (series: Series) => series.transactions.map((item) => item.id)

export default function RecurringPage() {
  // Counts up when something changed, so that everything is loaded again.
  const [revision, setRevision] = useState(0)
  const [error, setError] = useState<unknown>(null)
  const load = useCallback(
    (signal: AbortSignal) => {
      void revision
      return detectRecurring(signal)
    },
    [revision],
  )
  const result = useRequest(load)
  const found = result.value
  const [contractFrom, setContractFrom] = useState<Series | null>(null)
  const categories = useRequest(
    useCallback((signal: AbortSignal) => listCategories(signal), []),
  )

  async function act(action: () => Promise<unknown>) {
    setError(null)
    try {
      await action()
      setRevision((r) => r + 1)
    } catch (failure) {
      setError(failure)
    }
  }

  const candidates = found?.series.filter(
    (s) => !s.ended && s.reasons.length > 0,
  )

  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('recurring.heading')}
      </Typography>
      <Typography>{t('recurring.description')}</Typography>
      {result.error ? (
        <ErrorAlert subject={t('recurring.failed')} error={result.error} />
      ) : null}
      {error ? (
        <ErrorAlert subject={t('recurring.action.failed')} error={error} />
      ) : null}
      {result.loading && !found && (
        <Stack direction="row" spacing={1} role="status">
          <CircularProgress size={20} />
          <Typography>{t('recurring.loading')}</Typography>
        </Stack>
      )}
      {found && (
        <>
          {found.totals.length > 0 && (
            <Stack spacing={0.5}>
              <Typography variant="h5" component="h2">
                {t('recurring.totals')}
              </Typography>
              {found.totals.map((total) => (
                <Typography key={total.currency} role="status">
                  {t('recurring.totals.line', {
                    currency: total.currency,
                    monthly: formatMoney(
                      total.monthly_minor,
                      total.currency,
                      total.currency_exponent,
                    ),
                    yearly: formatMoney(
                      total.yearly_minor,
                      total.currency,
                      total.currency_exponent,
                    ),
                    count: total.count,
                  })}
                </Typography>
              ))}
            </Stack>
          )}
          <Stack spacing={1}>
            <Typography variant="h5" component="h2">
              {t('recurring.suggestions')}
            </Typography>
            {found.suggestions.length === 0 ? (
              <Typography>{t('recurring.suggestions.none')}</Typography>
            ) : (
              found.suggestions.map((suggestion) => (
                <SeriesCard
                  key={ids(suggestion).join('-')}
                  series={suggestion}
                  kind="suggestion"
                  onConfirm={() =>
                    void act(() => confirmSeries(ids(suggestion)))
                  }
                  onReject={() =>
                    void act(() => rejectSuggestion(ids(suggestion)))
                  }
                />
              ))
            )}
            <Button
              onClick={() => setRevision((r) => r + 1)}
              sx={{ alignSelf: 'flex-start' }}
            >
              {t('recurring.search')}
            </Button>
          </Stack>
          <Stack spacing={1}>
            <Typography variant="h5" component="h2">
              {t('recurring.candidates')}
            </Typography>
            <Typography variant="body2">
              {t('recurring.candidates.description')}
            </Typography>
            {candidates?.length === 0 ? (
              <Typography>{t('recurring.candidates.none')}</Typography>
            ) : (
              <ul aria-label={t('recurring.candidates')}>
                {candidates?.map((series) => (
                  <li key={series.id}>
                    <strong>{seriesName(series)}</strong>
                    {': '}
                    {series.reasons
                      .map((reason) => t(`recurring.reason.${reason}`))
                      .join(' ')}
                  </li>
                ))}
              </ul>
            )}
          </Stack>
          <CollapsibleSection
            area="recurring"
            storageKey="series"
            title={t('recurring.series')}
            count={found.series.length}
          >
            {found.series.length === 0 ? (
              <Typography>{t('recurring.series.none')}</Typography>
            ) : (
              found.series.map((series) => (
                <SeriesCard
                  key={series.id}
                  series={series}
                  kind="series"
                  mergeTargets={found.series.filter(
                    (other) =>
                      other.id !== series.id &&
                      other.currency === series.currency,
                  )}
                  onEnd={(ended) => void act(() => setEnded(series.id, ended))}
                  onForget={() => void act(() => forgetSeries(series.id))}
                  onMerge={(otherId) =>
                    void act(() => mergeSeries(series.id, otherId))
                  }
                  onCreateContract={() => setContractFrom(series)}
                  onDocumentsChanged={() => setRevision((r) => r + 1)}
                />
              ))
            )}
          </CollapsibleSection>
          <CollapsibleSection
            area="recurring"
            storageKey="rejected"
            title={t('recurring.rejected')}
            count={found.rejected.length}
          >
            {found.rejected.length === 0 ? (
              <Typography>{t('recurring.rejected.none')}</Typography>
            ) : (
              found.rejected.map((series) => (
                <SeriesCard
                  key={series.id}
                  series={series}
                  kind="rejected"
                  onForget={() => void act(() => forgetSeries(series.id))}
                />
              ))
            )}
          </CollapsibleSection>
        </>
      )}
      {contractFrom && found && (
        <ContractDialog
          series={contractFrom}
          categories={categories.value ?? []}
          // Series that already pay for a contract cannot be linked again.
          taken={found.series.filter((s) => s.contract).map((s) => s.id)}
          onSaved={() => {
            setContractFrom(null)
            setRevision((r) => r + 1)
          }}
          onClose={() => setContractFrom(null)}
        />
      )}
    </Stack>
  )
}
