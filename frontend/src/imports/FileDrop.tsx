import Button from '@mui/material/Button'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useEffect, useRef } from 'react'

import { t } from '../i18n'

const ACCEPTED = '.xml,.zip,.csv,.xlsx'

function carriesFiles(event: { dataTransfer: DataTransfer | null }) {
  return event.dataTransfer?.types.includes('Files') ?? false
}

interface Props {
  onFiles: (files: File[]) => void
}

export default function FileDrop({ onFiles }: Props) {
  const input = useRef<HTMLInputElement>(null)

  // A file dropped beside the zone would otherwise open in place of the app.
  useEffect(() => {
    const keep = (event: DragEvent) => {
      if (carriesFiles(event)) event.preventDefault()
    }
    window.addEventListener('dragover', keep)
    window.addEventListener('drop', keep)
    return () => {
      window.removeEventListener('dragover', keep)
      window.removeEventListener('drop', keep)
    }
  }, [])

  return (
    <Paper
      variant="outlined"
      data-testid="drop-zone"
      sx={{ p: 4, borderStyle: 'dashed', borderWidth: 2 }}
      onDragOver={(event) => {
        if (carriesFiles(event)) event.preventDefault()
      }}
      onDrop={(event) => {
        event.preventDefault()
        onFiles([...event.dataTransfer.files])
      }}
    >
      <Stack spacing={2} sx={{ alignItems: 'center' }}>
        <Typography>{t('files.drop')}</Typography>
        <Button variant="contained" onClick={() => input.current?.click()}>
          {t('files.choose')}
        </Button>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          accept={ACCEPTED}
          aria-label={t('files.label')}
          onChange={(event) => {
            onFiles([...(event.target.files ?? [])])
            // So that the same file can be chosen again.
            event.target.value = ''
          }}
        />
      </Stack>
    </Paper>
  )
}
