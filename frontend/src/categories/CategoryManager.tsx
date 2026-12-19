import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Checkbox from '@mui/material/Checkbox'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import FormControlLabel from '@mui/material/FormControlLabel'
import List from '@mui/material/List'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import {
  changeCategory,
  createCategory,
  deleteCategory,
  MAX_CATEGORY_NAME_LENGTH,
  type Category,
} from '../api/categories'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import Select from '../imports/Select'
import CategorySelect from './CategorySelect'
import MergeDialog from './MergeDialog'

interface Props {
  categories: Category[]
  onChanged: () => void
}

type Editing =
  | { kind: 'rename'; category: Category }
  | { kind: 'merge'; category: Category }
  | { kind: 'delete'; category: Category }
  | null

export default function CategoryManager({ categories, onChanged }: Props) {
  const [name, setName] = useState('')
  const [parent, setParent] = useState('')
  const [needsProof, setNeedsProof] = useState(false)
  const [editing, setEditing] = useState<Editing>(null)
  const [error, setError] = useState<unknown>(null)
  const [notice, setNotice] = useState('')
  const topLevel = categories.filter((c) => c.parent_id === null)

  async function add() {
    setError(null)
    setNotice('')
    try {
      await createCategory(
        name,
        parent === '' ? null : Number(parent),
        needsProof,
      )
      setName('')
      setNeedsProof(false)
      onChanged()
    } catch (failure) {
      setError(failure)
    }
  }

  return (
    <Stack spacing={2} component="section" aria-labelledby="categories-title">
      <Typography variant="h5" component="h2" id="categories-title">
        {t('category.heading')}
      </Typography>
      <form
        onSubmit={(event) => {
          event.preventDefault()
          void add()
        }}
        aria-label={t('category.add')}
      >
        <Stack direction={{ xs: 'column', md: 'row' }} spacing={2}>
          <TextField
            label={t('category.name')}
            value={name}
            onChange={(event) => setName(event.target.value)}
            slotProps={{ htmlInput: { maxLength: MAX_CATEGORY_NAME_LENGTH } }}
            fullWidth
          />
          <Select
            label={t('category.parent')}
            value={parent}
            onChange={setParent}
          >
            <option value="">{t('category.top.none')}</option>
            {topLevel.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </Select>
          <ProofCheckbox checked={needsProof} onChange={setNeedsProof} />
          <Button
            type="submit"
            variant="contained"
            disabled={name.trim() === ''}
            sx={{ flexShrink: 0 }}
          >
            {t('category.add')}
          </Button>
        </Stack>
      </form>
      {error ? (
        <ErrorAlert subject={t('category.change.failed')} error={error} />
      ) : null}
      {notice && <Alert severity="success">{notice}</Alert>}
      <List aria-label={t('category.list')} dense>
        {categories.map((category) => (
          <ListItem
            key={category.id}
            sx={{ pl: category.parent_id === null ? 2 : 6 }}
            secondaryAction={
              <Stack direction="row" spacing={1}>
                <Button
                  size="small"
                  aria-label={t('category.rename.label', {
                    name: category.name,
                  })}
                  onClick={() => setEditing({ kind: 'rename', category })}
                >
                  {t('category.rename')}
                </Button>
                <Button
                  size="small"
                  aria-label={t('category.merge.label', {
                    name: category.name,
                  })}
                  onClick={() => setEditing({ kind: 'merge', category })}
                >
                  {t('category.merge')}
                </Button>
                <Button
                  size="small"
                  color="error"
                  aria-label={t('category.delete.label', {
                    name: category.name,
                  })}
                  onClick={() => setEditing({ kind: 'delete', category })}
                >
                  {t('category.delete')}
                </Button>
              </Stack>
            }
          >
            <ListItemText
              primary={category.name}
              secondary={[
                t('category.counts', {
                  transactions: category.transaction_count,
                  rules: category.rule_count,
                }),
                category.needs_proof ? t('category.proof.marked') : null,
              ]
                .filter(Boolean)
                .join(' · ')}
              slotProps={{
                primary: {
                  sx: {
                    fontWeight: category.parent_id === null ? 'bold' : 'normal',
                  },
                },
              }}
            />
          </ListItem>
        ))}
      </List>
      {editing?.kind === 'rename' && (
        <RenameDialog
          category={editing.category}
          categories={categories}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            onChanged()
          }}
        />
      )}
      {editing?.kind === 'merge' && (
        <MergeDialog
          category={editing.category}
          categories={categories}
          onClose={() => setEditing(null)}
          onMerged={(transactions, rules) => {
            setEditing(null)
            setNotice(t('category.merge.done', { transactions, rules }))
            onChanged()
          }}
        />
      )}
      {editing?.kind === 'delete' && (
        <DeleteDialog
          category={editing.category}
          categories={categories}
          onClose={() => setEditing(null)}
          onDeleted={(transactions, rules) => {
            setEditing(null)
            setNotice(t('category.delete.done', { transactions, rules }))
            onChanged()
          }}
        />
      )}
    </Stack>
  )
}

function RenameDialog({
  category,
  categories,
  onClose,
  onSaved,
}: {
  category: Category
  categories: Category[]
  onClose: () => void
  onSaved: () => void
}) {
  const [name, setName] = useState(category.name)
  const [parent, setParent] = useState(
    category.parent_id === null ? '' : String(category.parent_id),
  )
  const [needsProof, setNeedsProof] = useState(category.needs_proof)
  const [error, setError] = useState<unknown>(null)
  const hasChildren = categories.some((c) => c.parent_id === category.id)

  async function save() {
    setError(null)
    try {
      await changeCategory(category.id, {
        name,
        parent_id: parent === '' ? null : Number(parent),
        needs_proof: needsProof,
      })
      onSaved()
    } catch (failure) {
      setError(failure)
    }
  }

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="xs">
      <DialogTitle>{t('category.rename.title')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <TextField
            label={t('category.name')}
            value={name}
            onChange={(event) => setName(event.target.value)}
            slotProps={{ htmlInput: { maxLength: MAX_CATEGORY_NAME_LENGTH } }}
            fullWidth
          />
          <Select
            label={t('category.parent')}
            value={parent}
            onChange={setParent}
            // An entry with subcategories has to stay on the top level.
            disabled={hasChildren}
          >
            <option value="">{t('category.top.none')}</option>
            {categories
              .filter((c) => c.parent_id === null && c.id !== category.id)
              .map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
          </Select>
          <ProofCheckbox checked={needsProof} onChange={setNeedsProof} />
          {error ? (
            <ErrorAlert subject={t('category.change.failed')} error={error} />
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('category.cancel')}</Button>
        <Button
          variant="contained"
          disabled={name.trim() === ''}
          onClick={() => void save()}
        >
          {t('category.save')}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

function DeleteDialog({
  category,
  categories,
  onClose,
  onDeleted,
}: {
  category: Category
  categories: Category[]
  onClose: () => void
  onDeleted: (transactions: number, rules: number) => void
}) {
  const [replacement, setReplacement] = useState('')
  const [error, setError] = useState<unknown>(null)
  const children = categories.filter((c) => c.parent_id === category.id)

  async function confirm() {
    setError(null)
    try {
      const moved = await deleteCategory(category.id, Number(replacement))
      onDeleted(moved.moved_transactions, moved.moved_rules)
    } catch (failure) {
      setError(failure)
    }
  }

  return (
    <Dialog open onClose={onClose} fullWidth maxWidth="xs">
      <DialogTitle>
        {t('category.delete.title')}: {category.name}
      </DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ pt: 1 }}>
          <Typography>
            {t('category.delete.explain', {
              children: children.length ? t('category.delete.children') : '',
            })}
          </Typography>
          <CategorySelect
            label={t('category.delete.replacement')}
            categories={categories}
            value={replacement}
            onChange={setReplacement}
            empty={t('category.choose')}
            exclude={[category.id, ...children.map((c) => c.id)]}
          />
          {error ? (
            <ErrorAlert subject={t('category.delete.failed')} error={error} />
          ) : null}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('category.cancel')}</Button>
        <Button
          color="error"
          variant="contained"
          disabled={replacement === ''}
          onClick={() => void confirm()}
        >
          {t('category.delete.confirm')}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

function ProofCheckbox({
  checked,
  onChange,
}: {
  checked: boolean
  onChange: (checked: boolean) => void
}) {
  return (
    <FormControlLabel
      control={
        <Checkbox
          checked={checked}
          onChange={(event) => onChange(event.target.checked)}
        />
      }
      label={t('category.proof')}
      sx={{ flexShrink: 0 }}
    />
  )
}
