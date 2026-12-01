import Button from '@mui/material/Button'
import Dialog from '@mui/material/Dialog'
import DialogActions from '@mui/material/DialogActions'
import DialogContent from '@mui/material/DialogContent'
import DialogTitle from '@mui/material/DialogTitle'
import List from '@mui/material/List'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import { deleteProfile, type SavedProfile } from '../api/csv'
import { t } from '../i18n'
import ErrorAlert from './ErrorAlert'

interface DialogProps {
  profile: SavedProfile
  onDataChanged: () => void
  onClose: () => void
}

function DeleteDialog({ profile, onDataChanged, onClose }: DialogProps) {
  const [deleting, setDeleting] = useState(false)
  const [error, setError] = useState<unknown>(null)

  async function remove() {
    setDeleting(true)
    setError(null)
    try {
      await deleteProfile(profile.id)
      onClose()
    } catch (failure) {
      setError(failure)
      setDeleting(false)
    }
    onDataChanged()
  }

  return (
    <Dialog open onClose={deleting ? undefined : onClose} fullWidth>
      <DialogTitle>{t('profiles.delete.title')}</DialogTitle>
      <DialogContent>
        <Stack spacing={2}>
          {error !== null && (
            <ErrorAlert subject={profile.name} error={error} />
          )}
          <Typography sx={{ overflowWrap: 'anywhere' }}>
            {t('profiles.delete.effect', { name: profile.name })}
          </Typography>
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={deleting}>
          {t('dialog.cancel')}
        </Button>
        <Button
          variant="contained"
          color="error"
          onClick={() => void remove()}
          disabled={deleting}
        >
          {t('profiles.delete.confirm')}
        </Button>
      </DialogActions>
    </Dialog>
  )
}

interface Props {
  profiles: SavedProfile[]
  onDataChanged: () => void
}

/** The saved CSV profiles. Nothing is shown while there is none. */
export default function CsvProfiles({ profiles, onDataChanged }: Props) {
  const [chosen, setChosen] = useState<SavedProfile | null>(null)

  return (
    <>
      {profiles.length > 0 && (
        <Stack spacing={1}>
          <Typography variant="h5" component="h2" id="csv-profiles">
            {t('profiles.heading')}
          </Typography>
          <List dense aria-labelledby="csv-profiles">
            {profiles.map((profile) => (
              <ListItem
                key={profile.id}
                disableGutters
                sx={{ gap: 2, justifyContent: 'space-between' }}
              >
                <ListItemText
                  primary={profile.name}
                  sx={{ overflowWrap: 'anywhere' }}
                />
                <Button
                  onClick={() => setChosen(profile)}
                  aria-label={t('profiles.delete.label', {
                    name: profile.name,
                  })}
                >
                  {t('profiles.delete')}
                </Button>
              </ListItem>
            ))}
          </List>
        </Stack>
      )}
      {chosen && (
        <DeleteDialog
          profile={chosen}
          onDataChanged={onDataChanged}
          onClose={() => setChosen(null)}
        />
      )}
    </>
  )
}
