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

import BackupPage from './backup/BackupPage'
import CategoriesPage from './categories/CategoriesPage'
import ContractsPage from './contracts/ContractsPage'
import DashboardPage from './dashboard/DashboardPage'
import HealthStatus from './HealthStatus'
import { t } from './i18n'
import ImportPage from './imports/ImportPage'
import { theme } from './theme'
import type { FilterForm } from './transactions/criteria'
import TransactionsPage from './transactions/TransactionsPage'
import RecurringPage from './recurring/RecurringPage'
import SecuritiesPage from './securities/SecuritiesPage'
import TransfersPage from './transfers/TransfersPage'

type Area =
  'dashboard' |
  'transactions' |
  'inbox' |
  'transfers' |
  'recurring' |
  'contracts' |
  'securities' |
  'categories' |
  'import' |
  'backup'

export default function App() {
  const [area, setArea] = useState<Area>('dashboard')
  // Filters that a dashboard figure asked for; the key restarts the list.
  const [shown, setShown] = useState<{ form: FilterForm; key: number }>()

  function show(form: FilterForm) {
    setShown((previous) => ({ form, key: (previous?.key ?? 0) + 1 }))
    setArea('transactions')
  }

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
            onChange={(_, value: Area) => {
              if (value === 'transactions') setShown(undefined)
              setArea(value)
            }}
            aria-label={t('nav.label')}
          >
            <Tab value="dashboard" label={t('nav.dashboard')} />
            <Tab value="transactions" label={t('nav.transactions')} />
            <Tab value="inbox" label={t('nav.inbox')} />
            <Tab value="transfers" label={t('nav.transfers')} />
            <Tab value="recurring" label={t('nav.recurring')} />
            <Tab value="contracts" label={t('nav.contracts')} />
            <Tab value="securities" label={t('nav.securities')} />
            <Tab value="categories" label={t('nav.categories')} />
            <Tab value="import" label={t('nav.import')} />
            <Tab value="backup" label={t('nav.backup')} />
          </Tabs>
          {area === 'dashboard' ? (
            <DashboardPage onShow={show} />
          ) : area === 'transactions' ? (
            <TransactionsPage key={shown?.key} initialForm={shown?.form} />
          ) : area === 'inbox' ? (
            <TransactionsPage inbox />
          ) : area === 'transfers' ? (
            <TransfersPage />
          ) : area === 'recurring' ? (
            <RecurringPage />
          ) : area === 'contracts' ? (
            <ContractsPage />
          ) : area === 'securities' ? (
            <SecuritiesPage />
          ) : area === 'categories' ? (
            <CategoriesPage />
          ) : area === 'backup' ? (
            <BackupPage />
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
