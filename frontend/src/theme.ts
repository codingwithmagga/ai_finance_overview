import { createTheme } from '@mui/material/styles'

export const theme = createTheme({
  colorSchemes: { dark: true },
  // System fonts only: the app must not load anything from another host.
  typography: { fontFamily: 'system-ui, sans-serif' },
})
