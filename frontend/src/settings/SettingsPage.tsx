import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'

import { t } from '../i18n'
import LocalModelSettings from './LocalModelSettings'
import PaperlessSettings from './PaperlessSettings'
import PriceSettings from './PriceSettings'

export default function SettingsPage() {
  return (
    <Stack spacing={3}>
      <Typography variant="h4" component="h1">
        {t('settings.heading')}
      </Typography>
      <PriceSettings />
      <PaperlessSettings />
      <LocalModelSettings />
    </Stack>
  )
}
