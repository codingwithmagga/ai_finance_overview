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

import CategoriesPage from './categories/CategoriesPage'
import HealthStatus from './HealthStatus'
import { t } from './i18n'
import ImportPage from './imports/ImportPage'
import { theme } from './theme'
import TransactionsPage from './transactions/TransactionsPage'
import TransfersPage from './transfers/TransfersPage'

type Area = 'transactions' | 'inbox' | 'transfers' | 'categories' | 'import'

export default function App() {
  const [area, setArea] = useState<Area>('transactions')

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
            onChange={(_, value: Area) => setArea(value)}
            aria-label={t('nav.label')}
          >
            <Tab value="transactions" label={t('nav.transactions')} />
            <Tab value="inbox" label={t('nav.inbox')} />
            <Tab value="transfers" label={t('nav.transfers')} />
            <Tab value="categories" label={t('nav.categories')} />
            <Tab value="import" label={t('nav.import')} />
          </Tabs>
          {area === 'transactions' ? (
            <TransactionsPage />
          ) : area === 'inbox' ? (
            <TransactionsPage inbox />
          ) : area === 'transfers' ? (
            <TransfersPage />
          ) : area === 'categories' ? (
            <CategoriesPage />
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
