import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useId, useState } from 'react'

import {
  mergeCategory,
  planMerge,
  type Category,
  type MergePlan,
} from '../api/categories'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import CategorySelect from './CategorySelect'

interface Props {
  category: Category
  categories: Category[]
  onClose: () => void
  onMerged: (transactions: number, rules: number) => void
}

/** Shows what moves to the chosen target and merges only when confirmed. */
export default function MergeDialog({
  category,
  categories,
  onClose,
  onMerged,
}: Props) {
  const titleId = useId()
  const [target, setTarget] = useState('')
  const [revision, setRevision] = useState(0)
  const [understood, setUnderstood] = useState(false)
  const [merging, setMerging] = useState(false)
  const [mergeError, setMergeError] = useState<unknown>(null)
  const load = useCallback(
    (signal: AbortSignal) => {
      void revision
      return planMerge(category.id, Number(target), signal)
    },
    [category.id, target, revision],
  )
  const plan = useRequest(target === '' ? null : load)
  const shown = plan.loading || plan.error ? undefined : plan.value
  const error: unknown = mergeError ?? plan.error

  async function merge(token: string) {
    setMerging(true)
    setMergeError(null)
    try {
      const moved = await mergeCategory(category.id, Number(target), token)
      onMerged(moved.moved_transactions, moved.moved_rules)
    } catch (failure) {
      setMergeError(failure)
      setMerging(false)
      // Something may have changed: show what merging would do now.
      setUnderstood(false)
      setRevision((r) => r + 1)
    }
  }

  return (
    <Dialog
      open
      onClose={merging ? undefined : onClose}
      fullWidth
      aria-labelledby={titleId}
    >
      <DialogTitle id={titleId}>
        {t('category.merge.title', { name: category.name })}
      </DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Typography>
            {t('category.merge.explain', { name: category.name })}
          </Typography>
          <CategorySelect
            label={t('category.merge.target')}
            categories={categories}
            value={target}
            onChange={(value) => {
              setTarget(value)
              setUnderstood(false)
              setMergeError(null)
            }}
            empty={t('category.choose')}
            exclude={excludedTargets(category, categories)}
            disabled={merging}
          />
          {error ? (
            <ErrorAlert subject={t('category.merge.failed')} error={error} />
          ) : null}
          {target !== '' && plan.loading && (
            <CircularProgress aria-label={t('category.merge.loading')} />
          )}
          {shown && (
            <>
              <Effects plan={shown} name={category.name} />
              <FormControlLabel
                control={
                  <Checkbox
                    checked={understood}
                    onChange={(_, checked) => setUnderstood(checked)}
                  />
                }
                label={t('category.merge.understood')}
              />
            </>
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={merging}>
          {t('category.cancel')}
        </Button>
        <Button
          variant="contained"
          color="error"
          disabled={merging || !shown || !understood}
          onClick={() => {
            if (shown) void merge(shown.token)
          }}
        >
          {t('category.merge.confirm')}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

/**
 * Not itself and not its own subcategories. A category with subcategories
 * cannot go below a subcategory, since only two levels exist.
 */
function excludedTargets(category: Category, categories: Category[]) {
  const hasChildren = categories.some((c) => c.parent_id === category.id)
  return categories
    .filter(
      (c) =>
        c.id === category.id ||
        c.parent_id === category.id ||
        (hasChildren && c.parent_id !== null),
    )
    .map((c) => c.id)
}

function Effects({ plan, name }: { plan: MergePlan; name: string }) {
  const effectId = useId()
  const lines = [
    t('category.merge.transactions', { count: plan.transactions }),
    plan.manual_transactions > 0 &&
      t('category.merge.manual', { count: plan.manual_transactions }),
    t('category.merge.rules', { count: plan.rules }),
    plan.contracts > 0 &&
      t('category.merge.contracts', { count: plan.contracts }),
    plan.moved_subcategories.length > 0 &&
      t('category.merge.moved', {
        names: plan.moved_subcategories.join(', '),
      }),
    plan.joined_subcategories.length > 0 &&
      t('category.merge.joined', {
        names: plan.joined_subcategories.join(', '),
      }),
  ].filter((line): line is string => typeof line === 'string')

  return (
    <>
      <Typography id={effectId}>{t('category.merge.effect')}</Typography>
      <ul aria-labelledby={effectId}>
        {lines.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {plan.loses_proof && (
        <Alert severity="warning">{t('category.merge.proof')}</Alert>
      )}
      <Typography>{t('category.merge.final', { name })}</Typography>
    </>
  )
}
