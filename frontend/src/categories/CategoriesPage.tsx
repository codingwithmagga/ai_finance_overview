import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useState } from 'react'

import { listAccounts } from '../api/accounts'
import { listCategories, listRules } from '../api/categories'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import CategoryManager from './CategoryManager'
import RuleManager from './RuleManager'

export default function CategoriesPage() {
  // Counts up after every change, so that the lists are loaded again.
  const [revision, setRevision] = useState(0)
  const reload = () => setRevision((r) => r + 1)

  const categories = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return listCategories(signal)
      },
      [revision],
    ),
  )
  const rules = useRequest(
    useCallback(
      (signal: AbortSignal) => {
        void revision
        return listRules(signal)
      },
      [revision],
    ),
  )
  const accounts = useRequest(
    useCallback((signal: AbortSignal) => listAccounts(signal), []),
  )

  return (
    <Stack spacing={4}>
      <Typography variant="h4" component="h1">
        {t('category.page')}
      </Typography>
      {categories.error ? (
        <ErrorAlert subject={t('category.failed')} error={categories.error} />
      ) : null}
      {rules.error ? (
        <ErrorAlert subject={t('rules.failed')} error={rules.error} />
      ) : null}
      {categories.value && rules.value ? (
        <>
          <RuleManager
            rules={rules.value}
            categories={categories.value}
            accounts={accounts.value ?? []}
            onChanged={reload}
          />
          <CategoryManager categories={categories.value} onChanged={reload} />
        </>
      ) : (
        !categories.error &&
        !rules.error && (
          <Stack direction="row" spacing={1} role="status">
            <CircularProgress size={20} />
            <Typography>{t('tx.loading')}</Typography>
          </Stack>
        )
      )}
    </Stack>
  )
}
