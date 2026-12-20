import AppBar from '@mui/material/AppBar'
import Box from '@mui/material/Box'
import Container from '@mui/material/Container'
import CssBaseline from '@mui/material/CssBaseline'
import Drawer from '@mui/material/Drawer'
import IconButton from '@mui/material/IconButton'
import Stack from '@mui/material/Stack'
import { ThemeProvider } from '@mui/material/styles'
import SvgIcon from '@mui/material/SvgIcon'
import Toolbar from '@mui/material/Toolbar'
import Typography from '@mui/material/Typography'
import useMediaQuery from '@mui/material/useMediaQuery'
import { lazy, useState } from 'react'

import AreaFrame from './AreaFrame'
import HealthStatus from './HealthStatus'
import { t } from './i18n'
import type { Area } from './navigation/areas'
import AreaNavigation from './navigation/AreaNavigation'
import { theme } from './theme'
import type { FilterForm } from './transactions/criteria'

const NAVIGATION_WIDTH = 260

// Each area is loaded on first use, so the app starts with less code.
const AccountsPage = lazy(() => import('./accounts/AccountsPage'))
const BackupPage = lazy(() => import('./backup/BackupPage'))
const BuildingSavingsPage = lazy(
  () => import('./buildingSavings/BuildingSavingsPage'),
)
const CategoriesPage = lazy(() => import('./categories/CategoriesPage'))
const CategoryReportPage = lazy(() => import('./dashboard/CategoryReportPage'))
const ContractsPage = lazy(() => import('./contracts/ContractsPage'))
const DashboardPage = lazy(() => import('./dashboard/DashboardPage'))
const ImportPage = lazy(() => import('./imports/ImportPage'))
const MissingProofPage = lazy(() => import('./proof/MissingProofPage'))
const RecurringPage = lazy(() => import('./recurring/RecurringPage'))
const SecuritiesPage = lazy(() => import('./securities/SecuritiesPage'))
const SettingsPage = lazy(() => import('./settings/SettingsPage'))
const TransactionsPage = lazy(() => import('./transactions/TransactionsPage'))
const TransfersPage = lazy(() => import('./transfers/TransfersPage'))

export default function App() {
  const [area, setArea] = useState<Area>('dashboard')
  // Filters that a dashboard figure asked for; the key restarts the list.
  const [shown, setShown] = useState<{ form: FilterForm; key: number }>()
  // Wide screens show the navigation beside the page, narrow ones as a menu.
  const wide = useMediaQuery(theme.breakpoints.up('md'))
  const [menuOpen, setMenuOpen] = useState(false)
  // A wide screen has no menu; close it so it does not reopen when narrow.
  if (wide && menuOpen) setMenuOpen(false)

  function show(form: FilterForm) {
    setShown((previous) => ({ form, key: (previous?.key ?? 0) + 1 }))
    setArea('transactions')
  }

  function choose(next: Area) {
    if (next === 'transactions') setShown(undefined)
    setArea(next)
    setMenuOpen(false)
  }

  const navigation = <AreaNavigation area={area} onSelect={choose} />

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <AppBar position="static">
        <Toolbar>
          {!wide && (
            <IconButton
              color="inherit"
              edge="start"
              aria-label={t('nav.open')}
              onClick={() => setMenuOpen(true)}
              sx={{ mr: 1 }}
            >
              <MenuIcon />
            </IconButton>
          )}
          <Typography variant="h6" component="p">
            {t('app.title')}
          </Typography>
        </Toolbar>
      </AppBar>
      <Box sx={{ display: 'flex' }}>
        {wide ? (
          <Box
            sx={{
              width: NAVIGATION_WIDTH,
              flexShrink: 0,
              borderRight: 1,
              borderColor: 'divider',
            }}
          >
            <Box sx={{ position: 'sticky', top: 0 }}>{navigation}</Box>
          </Box>
        ) : (
          <Drawer open={menuOpen} onClose={() => setMenuOpen(false)}>
            <Box sx={{ width: NAVIGATION_WIDTH }}>{navigation}</Box>
          </Drawer>
        )}
        <Container component="main" maxWidth="lg" sx={{ py: 4, minWidth: 0 }}>
          <Stack spacing={2}>
            <HealthStatus />
            {/* A new area starts without the failure of the previous one. */}
            <AreaFrame key={area}>
              {area === 'dashboard' ? (
                <DashboardPage onShow={show} />
              ) : area === 'categoryReport' ? (
                <CategoryReportPage onShow={show} />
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
              ) : area === 'proof' ? (
                <MissingProofPage />
              ) : area === 'securities' ? (
                <SecuritiesPage />
              ) : area === 'buildingSavings' ? (
                <BuildingSavingsPage />
              ) : area === 'accounts' ? (
                <AccountsPage />
              ) : area === 'categories' ? (
                <CategoriesPage />
              ) : area === 'backup' ? (
                <BackupPage />
              ) : area === 'settings' ? (
                <SettingsPage />
              ) : (
                <Stack spacing={2}>
                  <Typography variant="h4" component="h1">
                    {t('start.heading')}
                  </Typography>
                  <Typography>{t('start.description')}</Typography>
                  <ImportPage />
                </Stack>
              )}
            </AreaFrame>
          </Stack>
        </Container>
      </Box>
    </ThemeProvider>
  )
}

function MenuIcon() {
  return (
    <SvgIcon>
      <path d="M3 18h18v-2H3zm0-5h18v-2H3zm0-7v2h18V6z" />
    </SvgIcon>
  )
}
