/** Values a contract document states, taken over into the contract form. */

import type { DocumentFields, FieldName } from '../api/contractDocuments'
import type { Duration } from '../api/contracts'
import { formatDate, formatSum } from '../format'
import { t } from '../i18n'
import { priceInput, type ContractForm, type DurationForm } from './form'

type Values = { [K in FieldName]: NonNullable<DocumentFields[K]['value']> }

function durationText(duration: Duration): string {
  return `${duration.count} ${t(`contracts.unit.${duration.unit}`)}`
}

function durationForm(duration: Duration): DurationForm {
  return { count: String(duration.count), unit: duration.unit }
}

/** A value from the document, as the dialog shows it. */
export function valueText<K extends FieldName>(name: K, value: Values[K]): string {
  const v = value as Values[FieldName]
  switch (name) {
    case 'contract_number':
      return v as string
    case 'start_date':
    case 'end_date':
      return formatDate(v as string)
    case 'minimum_term':
    case 'notice_period':
      return durationText(v as Duration)
    case 'renewal': {
      const renewal = v as Values['renewal']
      const label = t(`contracts.renewal.${renewal.renewal}`)
      return renewal.period
        ? `${label}: ${durationText(renewal.period)}`
        : label
    }
    case 'price': {
      const price = v as Values['price']
      return formatSum(
        price.amount_minor,
        price.currency,
        price.currency_exponent,
      )
    }
    case 'payment_interval':
      return t(`contracts.interval.${v as Values['payment_interval']}`)
  }
  return ''
}

/** The form with the value of one field taken over. */
function applyOne(
  form: ContractForm,
  name: FieldName,
  value: Values[FieldName],
): ContractForm {
  switch (name) {
    case 'contract_number':
      return { ...form, contractNumber: value as string }
    case 'start_date':
      return { ...form, startDate: value as string }
    case 'end_date':
      return { ...form, manualEnd: value as string }
    case 'minimum_term':
      return { ...form, minimumTerm: durationForm(value as Duration) }
    case 'notice_period':
      return { ...form, noticePeriod: durationForm(value as Duration) }
    case 'renewal': {
      const renewal = value as Values['renewal']
      return {
        ...form,
        renewal: renewal.renewal,
        renewalPeriod: renewal.period
          ? durationForm(renewal.period)
          : form.renewalPeriod,
      }
    }
    case 'price': {
      const price = value as Values['price']
      return {
        ...form,
        price: priceInput(price.amount_minor, price.currency_exponent),
        currency: price.currency,
      }
    }
    case 'payment_interval':
      return {
        ...form,
        paymentInterval: value as Values['payment_interval'],
      }
  }
  return form
}

/** The form with the chosen, found values taken over; others stay as they are. */
export function applyFields(
  form: ContractForm,
  fields: DocumentFields,
  chosen: readonly FieldName[],
): ContractForm {
  return chosen.reduce((result, name) => {
    const field = fields[name]
    if (field.status !== 'found' || field.value === null) return result
    return applyOne(result, name, field.value)
  }, form)
}

function durationKey(form: DurationForm): string {
  return form.count.trim() === '' ? '' : `${form.count.trim()} ${form.unit}`
}

/** What the form holds for a field, to compare; empty if nothing. */
function formKey(form: ContractForm, name: FieldName): string {
  switch (name) {
    case 'contract_number':
      return form.contractNumber.trim()
    case 'start_date':
      return form.startDate
    case 'end_date':
      return form.manualEnd
    case 'minimum_term':
      return durationKey(form.minimumTerm)
    case 'notice_period':
      return durationKey(form.noticePeriod)
    case 'renewal':
      return form.renewal === ''
        ? ''
        : form.renewal === 'fixed'
          ? `fixed ${durationKey(form.renewalPeriod)}`
          : form.renewal
    case 'price':
      return form.price.trim() === ''
        ? ''
        : `${form.price.trim()} ${form.currency.trim().toUpperCase()}`
    case 'payment_interval':
      return form.paymentInterval
  }
  return ''
}

export type Comparison = 'empty' | 'same' | 'different'

/**
 * How a found value relates to what the contract holds. A value the user
 * entered is never overwritten without being chosen explicitly.
 */
export function compare(
  form: ContractForm,
  fields: DocumentFields,
  name: FieldName,
): Comparison {
  const current = formKey(form, name)
  if (current === '') return 'empty'
  const taken = formKey(applyFields(form, fields, [name]), name)
  return taken === current ? 'same' : 'different'
}

/** What the contract holds for a field, as text for the dialog. */
export function currentText(form: ContractForm, name: FieldName): string {
  switch (name) {
    case 'contract_number':
      return form.contractNumber.trim()
    case 'start_date':
      return form.startDate ? formatDate(form.startDate) : ''
    case 'end_date':
      return form.manualEnd ? formatDate(form.manualEnd) : ''
    case 'minimum_term':
    case 'notice_period': {
      const duration = name === 'minimum_term' ? form.minimumTerm : form.noticePeriod
      return duration.count.trim() === ''
        ? ''
        : `${duration.count.trim()} ${t(`contracts.unit.${duration.unit}`)}`
    }
    case 'renewal': {
      if (form.renewal === '') return ''
      const label = t(`contracts.renewal.${form.renewal}`)
      const period = form.renewalPeriod.count.trim()
      return form.renewal === 'fixed' && period !== ''
        ? `${label}: ${period} ${t(`contracts.unit.${form.renewalPeriod.unit}`)}`
        : label
    }
    case 'price':
      return form.price.trim() === ''
        ? ''
        : `${form.price.trim()} ${form.currency.trim().toUpperCase()}`
    case 'payment_interval':
      return form.paymentInterval
        ? t(`contracts.interval.${form.paymentInterval}`)
        : ''
  }
  return ''
}
