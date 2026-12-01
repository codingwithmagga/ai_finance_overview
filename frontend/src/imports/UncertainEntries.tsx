import FormControlLabel from '@mui/material/FormControlLabel'
import Paper from '@mui/material/Paper'
import Radio from '@mui/material/Radio'
import RadioGroup from '@mui/material/RadioGroup'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'

import type { Decision, PreviewEntry } from '../api/imports'
import { t } from '../i18n'
import { offered, type Choice } from './decisions'
import { summaryOf } from './transactions'

const NEW = 'new'

interface Props {
  entries: PreviewEntry[]
  decisions: Decision[]
  onChoose: (position: number, choice: Choice) => void
}

export default function UncertainEntries({
  entries,
  decisions,
  onChoose,
}: Props) {
  return (
    <Stack spacing={1}>
      <Typography variant="subtitle1" component="h4">
        {t('preview.uncertain.heading')}
      </Typography>
      <Typography variant="body2">
        {t('preview.uncertain.explanation')}
      </Typography>
      {entries.map((entry) => {
        const own = decisions.find((d) => d.position === entry.position)
        const summary = summaryOf(entry.transaction)
        return (
          <Paper key={entry.position} variant="outlined" sx={{ p: 2 }}>
            <Typography sx={{ overflowWrap: 'anywhere' }}>{summary}</Typography>
            <RadioGroup
              aria-label={t('preview.uncertain.group', { entry: summary })}
              name={`entry-${entry.position}`}
              value={own ? String(own.same_as ?? NEW) : ''}
              onChange={(_, value) =>
                onChoose(entry.position, {
                  offered: offered(entry),
                  sameAs: value === NEW ? null : Number(value),
                })
              }
            >
              {entry.candidates.map((candidate) => (
                <FormControlLabel
                  key={candidate.id}
                  value={String(candidate.id)}
                  control={<Radio />}
                  // One transaction cannot be two entries.
                  disabled={decisions.some(
                    (d) =>
                      d.position !== entry.position &&
                      d.same_as === candidate.id,
                  )}
                  label={t('preview.uncertain.same', {
                    entry: summaryOf(candidate.transaction),
                  })}
                />
              ))}
              <FormControlLabel
                value={NEW}
                control={<Radio />}
                label={t('preview.uncertain.new')}
              />
            </RadioGroup>
          </Paper>
        )
      })}
    </Stack>
  )
}
