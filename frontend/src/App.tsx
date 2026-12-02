import AppBar from '@mui/material/AppBar'
import Container from '@mui/material/Container'
import CssBaseline from '@mui/material/CssBaseline'
import Stack from '@mui/material/Stack'
import { ThemeProvider } from '@mui/material/styles'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import Toolbar from '@mui/material/Toolbar'
import Typography from '@mui/material/Typography'
import { useState } from 'react'

import HealthStatus from './HealthStatus'
import { t } from './i18n'
import ImportPage from './imports/ImportPage'
import { theme } from './theme'
import TransactionsPage from './transactions/TransactionsPage'

export default function App() {
  const [area, setArea] = useState<'transactions' | 'import'>('transactions')

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <AppBar position="static">
        <Toolbar>
          <Typography variant="h6" component="p">
            {t('app.title')}
          </Typography>
        </Toolbar>
      </AppBar>
      <Container component="main" maxWidth="lg" sx={{ py: 4 }}>
        <Stack spacing={2}>
          <HealthStatus />
          <Tabs
            value={area}
            onChange={(_, value: 'transactions' | 'import') => setArea(value)}
            aria-label={t('nav.label')}
          >
            <Tab value="transactions" label={t('nav.transactions')} />
            <Tab value="import" label={t('nav.import')} />
          </Tabs>
          {area === 'transactions' ? (
            <TransactionsPage />
          ) : (
            <Stack spacing={2}>
              <Typography variant="h4" component="h1">
                {t('start.heading')}
              </Typography>
              <Typography>{t('start.description')}</Typography>
              <ImportPage />
            </Stack>
          )}
        </Stack>
      </Container>
    </ThemeProvider>
  )
}
