import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useCallback, useState, type ReactNode } from 'react'

import type { Account } from '../api/accounts'
import type { Category, Rule } from '../api/categories'
import CategorySelect from '../categories/CategorySelect'
import DocumentLinks from '../documents/DocumentLinks'
import ReceiptSuggestions from '../documents/ReceiptSuggestions'
import { ProofSection } from '../proof/Exemption'
import { categoryPath, describeRule } from '../categories/conditions'
import RuleDialog from '../categories/RuleDialog'
import { linkTransfer, unlinkTransfer } from '../api/transfers'
import {
  getTransaction,
  MAX_NOTE_LENGTH,
  saveNote,
  setCategory,
  type TransactionDetail,
} from '../api/transactions'
import {
  formatDate,
  formatDateTime,
  formatMoney,
  formatQuantity,
  formatOriginal,
} from '../format'
import { t } from '../i18n'
import ErrorAlert from '../imports/ErrorAlert'
import { useRequest } from '../useRequest'
import CostSection from './CostSection'
import { ruleFrom } from './ruleStart'

interface Props {
  transactionId: number
  accounts: Account[]
  categories: Category[]
  rules: Rule[]
  /** Something that the list shows has changed. */
  onChanged: () => void
  onClose: () => void
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Stack>
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
      <Typography component="div" sx={{ overflowWrap: 'anywhere' }}>
        {children ?? t('detail.none')}
      </Typography>
    </Stack>
  )
}

export default function DetailDialog({
  transactionId,
  accounts,
  categories,
  rules,
  onChanged,
  onClose,
}: Props) {
  const load = useCallback(
    (signal: AbortSignal) => getTransaction(transactionId, signal),
    [transactionId],
  )
  const loaded = useRequest(load)

  return (
    <Dialog
      open
      onClose={onClose}
      fullWidth
      maxWidth="sm"
      aria-labelledby="detail-title"
    >
      <DialogTitle id="detail-title">{t('detail.title')}</DialogTitle>
      <DialogContent>
        {loaded.error ? (
          <ErrorAlert subject={t('detail.failed')} error={loaded.error} />
        ) : loaded.value ? (
          <Details
            // A fresh form for every transaction.
            key={loaded.value.id}
            detail={loaded.value}
            accounts={accounts}
            categories={categories}
            rules={rules}
            onChanged={onChanged}
            onClose={onClose}
          />
        ) : (
          <Stack direction="row" spacing={1} role="status">
            <CircularProgress size={20} />
            <Typography>{t('detail.loading')}</Typography>
          </Stack>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>{t('detail.close')}</Button>
      </DialogActions>
    </Dialog>
  )
}

function Details({
  detail,
  accounts,
  categories,
  rules,
  onChanged,
  onClose,
}: {
  detail: TransactionDetail
  accounts: Account[]
  categories: Category[]
  rules: Rule[]
  onChanged: () => void
  onClose: () => void
}) {
  const [note, setNote] = useState(detail.note ?? '')
  const [saved, setSaved] = useState(detail.note ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [done, setDone] = useState(false)
  // Links and suggestions reload each other when one of them changes.
  const [documents, setDocuments] = useState(0)
  const origin = detail.import_origin

  function documentsChanged() {
    setDocuments((revision) => revision + 1)
    onChanged()
  }

  async function save() {
    setSaving(true)
    setError(null)
    setDone(false)
    try {
      const updated = await saveNote(detail.id, note)
      setNote(updated.note ?? '')
      setSaved(updated.note ?? '')
      setDone(true)
      onChanged()
    } catch (failure) {
      setError(failure)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Stack spacing={2}>
      <Field label={t('detail.amount')}>
        {formatMoney(
          detail.amount_minor,
          detail.currency,
          detail.currency_exponent,
        )}
      </Field>
      <Field label={t('detail.status')}>
        {t(`tx.status.${detail.status}`)}
      </Field>
      <Field label={t('detail.account')}>
        {accounts.find((a) => a.id === detail.account_id)?.name ??
          t('accounts.unknown')}
      </Field>
      {formatOriginal(detail) && (
        <Field label={t('detail.original')}>{formatOriginal(detail)}</Field>
      )}
      {detail.kind && (
        <>
          <Field label={t('detail.kind')}>{t(`tx.kind.${detail.kind}`)}</Field>
          <Field label={t('detail.security')}>{detail.security_name}</Field>
          <Field label={t('detail.symbol')}>{detail.symbol}</Field>
          <Field label={t('detail.quantity')}>
            {detail.quantity === null ? null : formatQuantity(detail.quantity)}
          </Field>
          <Field label={t('detail.price')}>
            {detail.price === null
              ? null
              : `${formatQuantity(detail.price)} ${detail.currency}`}
          </Field>
        </>
      )}
      {detail.kind === 'transfer_in' && (
        <CostSection detail={detail} onChanged={onChanged} />
      )}
      <Field label={t('detail.purchase')}>
        {detail.purchase_date ? formatDate(detail.purchase_date) : null}
      </Field>
      <Field label={t('detail.booking')}>
        {detail.booking_date ? formatDate(detail.booking_date) : null}
      </Field>
      <Field label={t('detail.value')}>
        {detail.value_date ? formatDate(detail.value_date) : null}
      </Field>
      <Field label={t('detail.counterparty')}>{detail.counterparty_name}</Field>
      <Field label={t('detail.iban')}>{detail.counterparty_iban}</Field>
      <Field label={t('detail.purpose')}>
        {detail.purpose_lines.length === 0
          ? null
          : detail.purpose_lines.map((line, index) => (
              // Lines can repeat, and the list never changes.
              <div key={index}>{line}</div>
            ))}
      </Field>
      {detail.reversal && (
        <Field label={t('detail.reversal')}>{t('detail.reversal.yes')}</Field>
      )}
      <Field label={t('detail.end_to_end')}>
        {detail.end_to_end_reference}
      </Field>
      <Field label={t('detail.mandate')}>{detail.mandate_reference}</Field>
      <Field label={t('detail.creditor')}>{detail.creditor_id}</Field>
      <Field label={t('detail.bank_reference')}>{detail.bank_reference}</Field>
      <Field label={t('detail.origin')}>
        {t('detail.origin.value', {
          file: origin.source_name,
          format: origin.source_format,
          date: formatDateTime(origin.imported_at),
        })}
      </Field>
      <CategorySection
        detail={detail}
        accounts={accounts}
        categories={categories}
        rules={rules}
        onChanged={onChanged}
        onRuleCreated={() => {
          onChanged()
          onClose()
        }}
      />
      <TransferSection
        detail={detail}
        accounts={accounts}
        onChanged={onChanged}
      />
      <DocumentLinks
        target={{ transaction_id: detail.id }}
        defaultKind="receipt"
        onChanged={documentsChanged}
        revision={documents}
      />
      <ReceiptSuggestions
        transactionId={detail.id}
        revision={documents}
        onLinked={documentsChanged}
      />
      <ProofSection
        transactionId={detail.id}
        initial={detail.proof_exemption}
        onChanged={onChanged}
      />
      <TextField
        label={t('note.label')}
        helperText={t('note.hint')}
        value={note}
        onChange={(event) => {
          setNote(event.target.value)
          setDone(false)
        }}
        multiline
        minRows={2}
        slotProps={{ htmlInput: { maxLength: MAX_NOTE_LENGTH } }}
        fullWidth
      />
      {error ? <ErrorAlert subject={t('note.failed')} error={error} /> : null}
      {done && <Alert severity="success">{t('note.saved')}</Alert>}
      <Button
        variant="outlined"
        onClick={() => void save()}
        disabled={saving || note.trim() === saved}
        sx={{ alignSelf: 'flex-start' }}
      >
        {saving ? t('note.saving') : t('note.save')}
      </Button>
    </Stack>
  )
}

function TransferSection({
  detail,
  accounts,
  onChanged,
}: {
  detail: TransactionDetail
  accounts: Account[]
  onChanged: () => void
}) {
  const [transfer, setTransfer] = useState(detail.transfer)
  const [partner, setPartner] = useState(detail.transfer_partner)
  const [error, setError] = useState<unknown>(null)

  async function run(action: () => Promise<void>) {
    setError(null)
    try {
      await action()
      onChanged()
    } catch (failure) {
      setError(failure)
    }
  }

  const mark = () =>
    run(async () => {
      const created = await linkTransfer([detail.id])
      setTransfer(created.transactions[0]?.transfer ?? null)
    })
  const unlink = () =>
    run(async () => {
      if (!transfer) return
      await unlinkTransfer(transfer.id)
      setTransfer(null)
      setPartner(null)
    })

  const summary = !transfer
    ? t('detail.transfer.none')
    : `${t(transfer.paired ? 'detail.transfer.paired' : 'detail.transfer.single')} ${t(`detail.transfer.source.${transfer.source}`)}`

  return (
    <Stack spacing={1}>
      <Field label={t('detail.transfer')}>{summary}</Field>
      {partner && (
        <Field label={t('detail.transfer.partner')}>
          {t('detail.transfer.partner.value', {
            account:
              accounts.find((a) => a.id === partner.account_id)?.name ??
              t('accounts.unknown'),
            date: partner.booking_date ? formatDate(partner.booking_date) : '',
            amount: formatMoney(
              partner.amount_minor,
              partner.currency,
              partner.currency_exponent,
            ),
          })}
        </Field>
      )}
      {error ? (
        <ErrorAlert subject={t('detail.transfer.failed')} error={error} />
      ) : null}
      {transfer ? (
        <Button
          variant="outlined"
          onClick={() => void unlink()}
          sx={{ alignSelf: 'flex-start' }}
        >
          {t('detail.transfer.unlink')}
        </Button>
      ) : detail.status === 'booked' ? (
        <Button
          variant="outlined"
          onClick={() => void mark()}
          sx={{ alignSelf: 'flex-start' }}
        >
          {t('detail.transfer.mark')}
        </Button>
      ) : null}
    </Stack>
  )
}

function CategorySection({
  detail,
  accounts,
  categories,
  rules,
  onChanged,
  onRuleCreated,
}: {
  detail: TransactionDetail
  accounts: Account[]
  categories: Category[]
  rules: Rule[]
  onChanged: () => void
  onRuleCreated: () => void
}) {
  const [assignment, setAssignment] = useState(detail.category)
  const [error, setError] = useState<unknown>(null)
  const [making, setMaking] = useState(false)

  async function choose(value: string) {
    setError(null)
    try {
      const updated = await setCategory(
        detail.id,
        value === '' ? null : Number(value),
      )
      setAssignment(updated.category)
      onChanged()
    } catch (failure) {
      setError(failure)
    }
  }

  const rule = rules.find((r) => r.id === assignment?.rule_id)
  const why = !assignment
    ? t('detail.category.none')
    : assignment.source === 'manual'
      ? t('detail.category.manual')
      : assignment.source === 'contract'
        ? detail.contract
          ? t('detail.category.contract', { contract: detail.contract.name })
          : t('detail.category.contract.unknown')
        : rule
          ? t('detail.category.rule', {
              rule: describeRule(rule.conditions, accounts),
            })
          : t('detail.category.rule.unknown')

  return (
    <Stack spacing={1}>
      <Field label={t('detail.category')}>
        {assignment
          ? categoryPath(categories, assignment.category_id)
          : t('tx.uncategorized')}
      </Field>
      <Typography variant="body2">{why}</Typography>
      <CategorySelect
        leavesOnly
        label={t('detail.category.set')}
        categories={categories}
        value={
          assignment?.source === 'manual' ? String(assignment.category_id) : ''
        }
        onChange={(value) => void choose(value)}
        empty={t('detail.category.automatic')}
      />
      {error ? (
        <ErrorAlert subject={t('detail.category.failed')} error={error} />
      ) : null}
      <Button
        variant="outlined"
        onClick={() => setMaking(true)}
        sx={{ alignSelf: 'flex-start' }}
      >
        {t('detail.category.rule.create')}
      </Button>
      {making && (
        <RuleDialog
          categories={categories}
          accounts={accounts}
          rule={null}
          start={{
            categoryId: assignment ? String(assignment.category_id) : '',
            conditions: ruleFrom({
              counterpartyName: detail.counterparty_name,
              purposeLine: detail.purpose_lines[0],
              merchant: detail.merchant,
            }),
          }}
          onClose={() => setMaking(false)}
          onSaved={onRuleCreated}
        />
      )}
    </Stack>
  )
}
