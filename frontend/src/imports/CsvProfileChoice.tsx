import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import type { SavedProfile } from '../api/csv'
import type { Upload } from '../api/imports'
import { t } from '../i18n'
import MappingDialog from './MappingDialog'
import Select from './Select'

interface Props {
  upload: Upload
  profiles: SavedProfile[]
  /** The chosen profile, or null to find it by the header. */
  profileId: number | null
  /** The profile that read the file, once there is a preview. */
  detected: number | null
  disabled: boolean
  onSelect: (id: number | null) => void
  onSaved: (profile: SavedProfile) => void
}

/** How a CSV file is read: with which profile, or with a new one. */
export default function CsvProfileChoice({
  upload,
  profiles,
  profileId,
  detected,
  disabled,
  onSelect,
  onSaved,
}: Props) {
  const [mapping, setMapping] = useState(false)
  const used = profiles.find((profile) => profile.id === detected)
  // A choice that is not listed, because it was deleted or is still loading.
  const unlisted =
    profileId !== null && !profiles.some((p) => p.id === profileId)

  return (
    <Stack spacing={1}>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
        <Stack sx={{ minWidth: 260 }}>
          <Select
            label={t('card.profile')}
            value={String(profileId ?? '')}
            onChange={(value) => onSelect(Number(value) || null)}
            disabled={disabled}
          >
            <option value="">{t('card.profile.automatic')}</option>
            {unlisted && (
              <option value={profileId}>{t('card.profile.unlisted')}</option>
            )}
            {profiles.map((profile) => (
              <option key={profile.id} value={profile.id}>
                {profile.name}
              </option>
            ))}
          </Select>
        </Stack>
        <Button onClick={() => setMapping(true)} disabled={disabled}>
          {t('card.profile.map')}
        </Button>
      </Stack>
      {used && (
        <Typography>
          {t('card.profile.used')} <strong>{used.name}</strong>
        </Typography>
      )}
      {mapping && (
        <MappingDialog
          upload={upload}
          onClose={() => setMapping(false)}
          onSaved={onSaved}
        />
      )}
    </Stack>
  )
}
