import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useId, useState } from 'react'

import { moveCategory, type Category } from '../api/categories'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import Select from '../imports/Select'

const TOP = 'top'

interface Props {
  category: Category
  categories: Category[]
  /** The new parent that is chosen at first, for example by dragging. */
  initialParent?: number
  onClose: () => void
  onMoved: () => void
}

/** Moves a category below another one or to the top level. */
export default function MoveDialog({
  category,
  categories,
  initialParent,
  onClose,
  onMoved,
}: Props) {
  const titleId = useId()
  const [place, setPlace] = useState(
    initialParent === undefined ? '' : String(initialParent),
  )
  const [moving, setMoving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const parent = categories.find((c) => String(c.id) === place)
  const children = categories.filter((c) => c.parent_id === category.id)
  const unproven =
    place === ''
      ? []
      : [category, ...children].filter(
          (c) =>
            !c.needs_proof &&
            !parent?.needs_proof &&
            categories.some((old) => old.id === c.parent_id && old.needs_proof),
        )

  async function move() {
    setMoving(true)
    setError(null)
    try {
      await moveCategory(category.id, place === TOP ? null : Number(place))
      onMoved()
    } catch (failure) {
      setError(failure)
      setMoving(false)
    }
  }

  return (
    <Dialog
      open
      onClose={moving ? undefined : onClose}
      fullWidth
      maxWidth="xs"
      aria-labelledby={titleId}
    >
      <DialogTitle id={titleId}>
        {t('category.move.title', { name: category.name })}
      </DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Select
            label={t('category.move.place')}
            value={place}
            onChange={(value) => {
              setPlace(value)
              setError(null)
            }}
            disabled={moving}
          >
            <option value="">{t('category.move.choose')}</option>
            {category.parent_id !== null && (
              <option value={TOP}>{t('category.move.top')}</option>
            )}
            {categories
              .filter((c) => canMoveBelow(category, c))
              .map((c) => (
                <option key={c.id} value={c.id}>
                  {t('category.move.below', { name: c.name })}
                </option>
              ))}
          </Select>
          <Typography>{t('category.move.explain')}</Typography>
          {parent && children.length > 0 && (
            <Alert severity="info">
              {t('category.move.children', {
                name: category.name,
                parent: parent.name,
                names: namesOf(children),
              })}
            </Alert>
          )}
          {unproven.length > 0 && (
            <Alert severity="warning">
              {t('category.move.proof', { names: namesOf(unproven) })}
            </Alert>
          )}
          {error ? (
            <ErrorAlert subject={t('category.move.failed')} error={error} />
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={moving}>
          {t('category.cancel')}
        </Button>
        <Button
          variant="contained"
          disabled={place === '' || moving}
          onClick={() => void move()}
        >
          {t('category.move')}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

function canMoveBelow(category: Category, parent: Category) {
  return (
    parent.parent_id === null &&
    parent.id !== category.id &&
    parent.id !== category.parent_id
  )
}

function namesOf(categories: Category[]) {
  return categories.map((c) => c.name).join(', ')
}
