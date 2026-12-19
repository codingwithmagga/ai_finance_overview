import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import Switch from '@mui/material/Switch'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import type { Account } from '../api/accounts'
import {
  changeRule,
  deleteRule,
  orderRules,
  type Category,
  type Rule,
} from '../api/categories'
import CollapsibleSection from '../CollapsibleSection'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { categoryPath, describeRule } from './conditions'
import RuleDialog from './RuleDialog'

interface Props {
  rules: Rule[]
  categories: Category[]
  accounts: Account[]
  onChanged: () => void
}

type Editing = { kind: 'edit'; rule: Rule } | { kind: 'new' } | null

export default function RuleManager({
  rules,
  categories,
  accounts,
  onChanged,
}: Props) {
  const [editing, setEditing] = useState<Editing>(null)
  const [deleting, setDeleting] = useState<{
    rule: Rule
    number: number
  } | null>(null)
  const [error, setError] = useState<unknown>(null)

  async function run(action: () => Promise<unknown>) {
    setError(null)
    try {
      await action()
    } catch (failure) {
      setError(failure)
    } finally {
      // Also after a failure, so that the list shows what is stored.
      onChanged()
    }
  }

  function move(index: number, offset: -1 | 1) {
    const ids = rules.map((rule) => rule.id)
    const moved = ids.splice(index, 1)
    ids.splice(index + offset, 0, ...moved)
    void run(() => orderRules(ids))
  }

  return (
    <CollapsibleSection
      area="categories"
      storageKey="rules"
      title={t('rules.heading')}
      count={rules.length}
    >
      <Typography>{t('rules.explain')}</Typography>
      <Button
        variant="contained"
        onClick={() => setEditing({ kind: 'new' })}
        sx={{ alignSelf: 'flex-start' }}
      >
        {t('rules.add')}
      </Button>
      {error ? (
        <ErrorAlert subject={t('rules.change.failed')} error={error} />
      ) : null}
      {rules.length === 0 ? (
        <Typography>{t('rules.empty')}</Typography>
      ) : (
        <TableContainer>
          <Table size="small" aria-label={t('rules.table')}>
            <TableHead>
              <TableRow>
                <TableCell>#</TableCell>
                <TableCell>{t('rules.column.when')}</TableCell>
                <TableCell>{t('rules.column.category')}</TableCell>
                <TableCell>{t('rules.column.active')}</TableCell>
                <TableCell>{t('rules.column.actions')}</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {rules.map((rule, index) => {
                const number = index + 1
                return (
                  <TableRow key={rule.id}>
                    <TableCell>{number}</TableCell>
                    <TableCell sx={{ overflowWrap: 'anywhere' }}>
                      {describeRule(rule.conditions, accounts)}
                    </TableCell>
                    <TableCell>
                      {categoryPath(categories, rule.category_id)}
                    </TableCell>
                    <TableCell>
                      <Switch
                        checked={rule.enabled}
                        onChange={(event) =>
                          void run(() =>
                            changeRule(rule.id, {
                              enabled: event.target.checked,
                            }),
                          )
                        }
                        slotProps={{
                          input: {
                            'aria-label': t('rules.enabled', { number }),
                          },
                        }}
                      />
                    </TableCell>
                    <TableCell>
                      <Stack direction="row" spacing={1}>
                        <Button
                          size="small"
                          disabled={index === 0}
                          aria-label={t('rules.up.label', { number })}
                          onClick={() => move(index, -1)}
                        >
                          {t('rules.up')}
                        </Button>
                        <Button
                          size="small"
                          disabled={index === rules.length - 1}
                          aria-label={t('rules.down.label', { number })}
                          onClick={() => move(index, 1)}
                        >
                          {t('rules.down')}
                        </Button>
                        <Button
                          size="small"
                          aria-label={t('rules.edit.label', { number })}
                          onClick={() => setEditing({ kind: 'edit', rule })}
                        >
                          {t('rules.edit')}
                        </Button>
                        <Button
                          size="small"
                          color="error"
                          aria-label={t('rules.delete.label', { number })}
                          onClick={() => setDeleting({ rule, number })}
                        >
                          {t('rules.delete')}
                        </Button>
                      </Stack>
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      {editing && (
        <RuleDialog
          categories={categories}
          accounts={accounts}
          rule={editing.kind === 'edit' ? editing.rule : null}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null)
            onChanged()
          }}
        />
      )}
      {deleting && (
        <Dialog open onClose={() => setDeleting(null)}>
          <DialogTitle>
            {t('rules.delete.confirm', { number: deleting.number })}
          </DialogTitle>
          <DialogContent />
          <DialogActions>
            <Button onClick={() => setDeleting(null)}>
              {t('rule.cancel')}
            </Button>
            <Button
              color="error"
              variant="contained"
              onClick={() => {
                const { rule } = deleting
                setDeleting(null)
                void run(() => deleteRule(rule.id))
              }}
            >
              {t('rules.delete.yes')}
            </Button>
          </DialogActions>
        </Dialog>
      )}
    </CollapsibleSection>
  )
}
