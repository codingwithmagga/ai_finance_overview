import Checkbox from '@mui/material/Checkbox'
import FormControl from '@mui/material/FormControl'
import FormControlLabel from '@mui/material/FormControlLabel'
import FormGroup from '@mui/material/FormGroup'
import FormLabel from '@mui/material/FormLabel'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'

import {
  DATE_FORMATS,
  DECIMAL_SEPARATORS,
  type DateFormat,
  type DecimalSeparator,
} from '../api/csv'
import { t } from '../i18n'
import {
  AMOUNT_KINDS,
  FIXED_CURRENCIES,
  OPTIONAL_COLUMNS,
  type AmountKind,
  statusIsBookingDate,
  type Draft,
} from './mapping'
import Select from './Select'

// The same bound as in the backend.
const MAX_VALUE_LENGTH = 200

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <Typography variant="subtitle1" component="h3">
        {title}
      </Typography>
      <Stack
        useFlexGap
        sx={{
          display: 'grid',
          gridTemplateColumns: { xs: '1fr', sm: '1fr 1fr' },
          gap: 2,
        }}
      >
        {children}
      </Stack>
    </>
  )
}

interface Props {
  header: string[]
  draft: Draft
  onChange: (changes: Partial<Draft>) => void
}

/** Which column means what, and how the values are written. */
export default function MappingFields({ header, draft, onChange }: Props) {
  // Unnamed columns cannot be referred to. A name that appears twice is
  // offered once; the server refuses it as ambiguous.
  const names = [...new Set(header.filter(Boolean))]

  function column(
    label: string,
    value: string,
    choose: (name: string) => void,
    none = '–',
  ) {
    return (
      <Select key={label} label={label} value={value} onChange={choose}>
        <option value="">{none}</option>
        {names.map((name) => (
          <option key={name} value={name}>
            {name}
          </option>
        ))}
      </Select>
    )
  }

  function value(
    key: 'outgoing' | 'incoming' | 'booked' | 'pending',
    label: string,
  ) {
    return (
      <TextField
        label={label}
        value={draft[key]}
        onChange={(event) => onChange({ [key]: event.target.value })}
        slotProps={{ htmlInput: { maxLength: MAX_VALUE_LENGTH } }}
      />
    )
  }

  function togglePurpose(name: string, checked: boolean) {
    // In the order of the file, whatever the order of the clicks.
    const purpose = names.filter((other) =>
      other === name ? checked : draft.purpose.includes(other),
    )
    onChange({ purpose })
  }

  return (
    <>
      <Group title={t('mapping.dates')}>
        {column(t('mapping.booking_date'), draft.booking_date, (booking_date) =>
          onChange({ booking_date }),
        )}
        <Select
          label={t('mapping.dateFormat')}
          value={draft.dateFormat}
          onChange={(format) => onChange({ dateFormat: format as DateFormat })}
        >
          {DATE_FORMATS.map((format) => (
            <option key={format} value={format}>
              {t(`mapping.dateFormat.${format}`)}
            </option>
          ))}
        </Select>
      </Group>

      <Group title={t('mapping.amounts')}>
        <Select
          label={t('mapping.amountKind')}
          value={draft.amountKind}
          onChange={(kind) => onChange({ amountKind: kind as AmountKind })}
        >
          {AMOUNT_KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {t(`mapping.amountKind.${kind}`)}
            </option>
          ))}
        </Select>
        <Select
          label={t('mapping.decimalSeparator')}
          value={draft.decimalSeparator}
          onChange={(separator) =>
            onChange({ decimalSeparator: separator as DecimalSeparator })
          }
        >
          {DECIMAL_SEPARATORS.map((separator) => (
            <option key={separator} value={separator}>
              {t(
                separator === ','
                  ? 'mapping.decimalSeparator.comma'
                  : 'mapping.decimalSeparator.point',
              )}
            </option>
          ))}
        </Select>
        {draft.amountKind !== 'split' &&
          column(t('mapping.amount'), draft.amount, (amount) =>
            onChange({ amount }),
          )}
        {draft.amountKind === 'signed' && (
          <FormControlLabel
            control={
              <Checkbox
                checked={draft.positiveIsOutgoing}
                onChange={(_, positiveIsOutgoing) =>
                  onChange({ positiveIsOutgoing })
                }
              />
            }
            label={t('mapping.positiveIsOutgoing')}
          />
        )}
        {draft.amountKind === 'indicator' && (
          <>
            {column(t('mapping.indicator'), draft.indicator, (indicator) =>
              onChange({ indicator }),
            )}
            {value('outgoing', t('mapping.outgoing'))}
            {value('incoming', t('mapping.incoming'))}
          </>
        )}
        {draft.amountKind === 'split' && (
          <>
            {column(t('mapping.debit'), draft.debit, (debit) =>
              onChange({ debit }),
            )}
            {column(t('mapping.credit'), draft.credit, (credit) =>
              onChange({ credit }),
            )}
          </>
        )}
        {draft.amountKind === 'signed' && (
          <>
            {column(
              t('mapping.originalAmount'),
              draft.originalAmount,
              (originalAmount) => onChange({ originalAmount }),
            )}
            {column(
              t('mapping.originalCurrency'),
              draft.originalCurrency,
              (originalCurrency) => onChange({ originalCurrency }),
            )}
          </>
        )}
        {column(
          t('mapping.currencyColumn'),
          draft.currencyColumn,
          (currencyColumn) => onChange({ currencyColumn }),
          t('mapping.currencyColumn.none'),
        )}
        {!draft.currencyColumn && (
          <Select
            label={t('mapping.currencyCode')}
            value={draft.currencyCode}
            onChange={(currencyCode) => onChange({ currencyCode })}
          >
            {FIXED_CURRENCIES.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </Select>
        )}
      </Group>

      <Group title={t('mapping.details')}>
        {OPTIONAL_COLUMNS.map((name) =>
          column(t(`mapping.${name}`), draft.optional[name], (chosen) =>
            onChange({ optional: { ...draft.optional, [name]: chosen } }),
          ),
        )}
      </Group>
      <FormControl component="fieldset">
        <FormLabel component="legend">{t('mapping.purpose')}</FormLabel>
        <FormGroup row>
          {names.map((name) => (
            <FormControlLabel
              key={name}
              control={
                <Checkbox
                  checked={draft.purpose.includes(name)}
                  onChange={(_, checked) => togglePurpose(name, checked)}
                />
              }
              label={name}
            />
          ))}
        </FormGroup>
      </FormControl>

      <Group title={t('mapping.status')}>
        {column(
          t('mapping.statusColumn'),
          draft.statusColumn,
          (statusColumn) => onChange({ statusColumn }),
          t('mapping.statusColumn.none'),
        )}
        {draft.statusColumn && !statusIsBookingDate(draft) && (
          <>
            {value('booked', t('mapping.booked'))}
            {value('pending', t('mapping.pending'))}
          </>
        )}
        {statusIsBookingDate(draft) && (
          <TextField
            label={t('mapping.pending')}
            helperText={t('mapping.pendingInBookingDate')}
            value={draft.pending}
            onChange={(event) => onChange({ pending: event.target.value })}
            slotProps={{ htmlInput: { maxLength: MAX_VALUE_LENGTH } }}
          />
        )}
      </Group>

      <FormControlLabel
        control={
          <Checkbox
            checked={draft.endsAtBlankRow}
            onChange={(_, endsAtBlankRow) => onChange({ endsAtBlankRow })}
          />
        }
        label={t('mapping.endsAtBlankRow')}
      />
    </>
  )
}
