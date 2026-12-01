import Accordion from '@mui/material/Accordion'
import AccordionDetails from '@mui/material/AccordionDetails'
import AccordionSummary from '@mui/material/AccordionSummary'
import Alert from '@mui/material/Alert'
import Chip from '@mui/material/Chip'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'

import type {
  Classification,
  Decision,
  Preview,
  ReportBalance,
} from '../api/imports'
import { formatMoney } from '../format'
import { t } from '../i18n'
import type { Choice } from './decisions'
import { describeLocation } from './messages'
import TransactionTable from './TransactionTable'
import UncertainEntries from './UncertainEntries'

const CLASSIFICATIONS = ['new', 'present', 'uncertain', 'pending'] as const
// Uncertain entries are always visible: they need a decision.
const SECTIONS = ['new', 'present', 'pending'] as const

function difference(balance: ReportBalance): string {
  const { difference_minor, currency, currency_exponent } = balance
  if (
    difference_minor === null ||
    currency === null ||
    currency_exponent === null
  ) {
    return '–'
  }
  return formatMoney(difference_minor, currency, currency_exponent)
}

function Balances({
  fileName,
  balances,
}: {
  fileName: string
  balances: ReportBalance[]
}) {
  const verified = balances.filter((b) => b.status === 'verified').length
  return (
    <>
      {verified > 0 && (
        <Typography variant="body2">
          {t('preview.balance.verified', { count: verified })}
        </Typography>
      )}
      {balances
        .filter((balance) => balance.status === 'not_verifiable')
        .map(({ report }) => (
          <Typography key={report} variant="body2">
            {t('preview.balance.not_verifiable', { report })}
          </Typography>
        ))}
      {balances
        .filter((balance) => balance.status === 'mismatch')
        .map((balance) => (
          <Alert key={balance.report} severity="error">
            {fileName}:{' '}
            {t('preview.balance.mismatch', {
              report: balance.report,
              difference: difference(balance),
            })}{' '}
            {t('preview.balance.mismatch.next')}
          </Alert>
        ))}
    </>
  )
}

interface Props {
  fileName: string
  preview: Preview
  decisions: Decision[]
  onChoose: (position: number, choice: Choice) => void
}

export default function PreviewDetails({
  fileName,
  preview,
  decisions,
  onChoose,
}: Props) {
  const entries = (classification: Classification) =>
    preview.entries.filter((e) => e.classification === classification)
  const uncertain = entries('uncertain')

  return (
    <Stack spacing={2}>
      <Stack direction="row" useFlexGap sx={{ flexWrap: 'wrap', gap: 1 }}>
        {CLASSIFICATIONS.map((name) => (
          <Chip
            key={name}
            label={t(`preview.count.${name}`, { count: preview.counts[name] })}
          />
        ))}
      </Stack>
      {preview.replaced_pending > 0 && (
        <Typography variant="body2">
          {t('preview.replaced', { count: preview.replaced_pending })}
        </Typography>
      )}
      <Balances fileName={fileName} balances={preview.balances} />
      {preview.notices.map((notice) => (
        <Alert key={notice.position} severity="warning" role="note">
          {t(`preview.notice.${notice.code}`, {
            location: describeLocation(notice),
          })}
        </Alert>
      ))}
      {uncertain.length > 0 && (
        <UncertainEntries
          entries={uncertain}
          decisions={decisions}
          onChoose={onChoose}
        />
      )}
      <div>
        {SECTIONS.filter((name) => entries(name).length > 0).map((name) => (
          <Accordion
            key={name}
            variant="outlined"
            disableGutters
            defaultExpanded={name === 'new'}
            slotProps={{ transition: { unmountOnExit: true } }}
          >
            <AccordionSummary expandIcon={<span aria-hidden>▾</span>}>
              {t(`preview.section.${name}`, { count: entries(name).length })}
            </AccordionSummary>
            <AccordionDetails>
              <TransactionTable
                label={t(`preview.table.${name}`)}
                entries={entries(name)}
              />
            </AccordionDetails>
          </Accordion>
        ))}
      </div>
    </Stack>
  )
}
