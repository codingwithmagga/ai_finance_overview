import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useId } from 'react'

import type { ImportBatch } from '../api/imports'
import { t } from '../i18n'
import OpenFile, { type FileProps } from './OpenFile'

interface Props extends FileProps {
  /** The import of this file, once it is confirmed. */
  imported: ImportBatch | undefined
  onImported: (batch: ImportBatch) => void
}

export default function FileCard({ imported, ...props }: Props) {
  const { file, onRemove } = props
  const heading = useId()

  return (
    <Paper
      component="section"
      variant="outlined"
      aria-labelledby={heading}
      sx={{ p: 2 }}
    >
      <Stack spacing={2}>
        <Typography
          id={heading}
          variant="h6"
          component="h3"
          sx={{ overflowWrap: 'anywhere' }}
        >
          {file.name}
        </Typography>
        {imported ? (
          <Alert
            severity="success"
            role="status"
            action={
              <Button
                color="inherit"
                onClick={onRemove}
                aria-label={t('card.close.label', { file: file.name })}
              >
                {t('card.close')}
              </Button>
            }
          >
            {t('card.imported', { count: imported.transaction_count })}
          </Alert>
        ) : (
          <OpenFile {...props} />
        )}
      </Stack>
    </Paper>
  )
}
