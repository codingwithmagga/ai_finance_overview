import Box from '@mui/material/Box'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import FormGroup from '@mui/material/FormGroup'
import FormLabel from '@mui/material/FormLabel'
import Typography from '@mui/material/Typography'

import { MAX_EXCLUDED, type Choice } from '../api/paperless'
import { t } from '../i18n'

/**
 * Checkboxes for the tags or document types of Paperless, at most
 * MAX_EXCLUDED. Chosen ones that Paperless did not list, for example while it
 * is off, stay shown by number.
 */
export default function ChoiceList({
  label,
  available,
  chosen,
  onChange,
}: {
  label: string
  available: Choice[]
  chosen: number[]
  onChange: (ids: number[]) => void
}) {
  const listed = new Set(available.map((choice) => choice.id))
  const options: Choice[] = [
    ...available,
    ...chosen
      .filter((id) => !listed.has(id))
      .map((id) => ({ id, name: t('suggestionSettings.unknown', { id }) })),
  ]
  const full = chosen.length >= MAX_EXCLUDED

  function toggle(id: number, checked: boolean) {
    onChange(
      checked
        ? [...chosen, id].sort((a, b) => a - b)
        : chosen.filter((other) => other !== id),
    )
  }

  return (
    <Box component="fieldset" sx={{ border: 0, p: 0, m: 0 }}>
      <FormLabel component="legend">{label}</FormLabel>
      {options.length === 0 ? (
        <Typography variant="body2" color="text.secondary">
          {t('suggestionSettings.noChoices')}
        </Typography>
      ) : (
        <FormGroup sx={{ maxHeight: 240, overflowY: 'auto', flexWrap: 'nowrap' }}>
          {options.map((option) => {
            const checked = chosen.includes(option.id)
            return (
              <FormControlLabel
                key={option.id}
                control={
                  <Checkbox
                    checked={checked}
                    disabled={!checked && full}
                    onChange={(event) => toggle(option.id, event.target.checked)}
                  />
                }
                label={option.name}
              />
            )
          })}
        </FormGroup>
      )}
    </Box>
  )
}
