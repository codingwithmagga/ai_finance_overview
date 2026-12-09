import Button from '@mui/material/Button'
import Collapse from '@mui/material/Collapse'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useId, useState, type ReactNode } from 'react'

import { t } from '../i18n'

// Only the open or closed state is kept, never anything about payments.
const STORAGE_PREFIX = 'finance-overview.recurring.collapsed.'
const COLLAPSED = '1'

function storedCollapsed(key: string): boolean {
  try {
    return localStorage.getItem(STORAGE_PREFIX + key) === COLLAPSED
  } catch {
    // Storage may be blocked; the section then simply starts open.
    return false
  }
}

function storeCollapsed(key: string, collapsed: boolean) {
  try {
    if (collapsed) {
      localStorage.setItem(STORAGE_PREFIX + key, COLLAPSED)
    } else {
      localStorage.removeItem(STORAGE_PREFIX + key)
    }
  } catch {
    // Remembering is a convenience; the section still works without it.
  }
}

interface Props {
  /** Names the stored state; must not contain payment data. */
  storageKey: string
  title: string
  count: number
  children: ReactNode
}

/** A section whose content can be hidden behind its heading. */
export default function CollapsibleSection({
  storageKey,
  title,
  count,
  children,
}: Props) {
  const contentId = useId()
  const [expanded, setExpanded] = useState(() => !storedCollapsed(storageKey))

  function toggle() {
    storeCollapsed(storageKey, expanded)
    setExpanded(!expanded)
  }

  return (
    <Stack spacing={1}>
      <Typography variant="h5" component="h2">
        <Button
          onClick={toggle}
          aria-expanded={expanded}
          // The content is unmounted while collapsed; never point at nothing.
          aria-controls={expanded ? contentId : undefined}
          color="inherit"
          startIcon={<span aria-hidden>{expanded ? '▾' : '▸'}</span>}
          sx={{ font: 'inherit', textTransform: 'none', px: 0.5, ml: -0.5 }}
        >
          {t('recurring.section.title', { title, count })}
        </Button>
      </Typography>
      <Collapse in={expanded} id={contentId} unmountOnExit>
        <Stack spacing={1}>{children}</Stack>
      </Collapse>
    </Stack>
  )
}
