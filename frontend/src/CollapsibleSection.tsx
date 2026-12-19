import Button from '@mui/material/Button'
import Collapse from '@mui/material/Collapse'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useId, useState, type ReactNode } from 'react'

import { t } from './i18n'

// Only the open or closed state is kept, never anything about the content.
const COLLAPSED = '1'

function storageName(area: string, key: string): string {
  return `finance-overview.${area}.collapsed.${key}`
}

function storedCollapsed(name: string): boolean {
  try {
    return localStorage.getItem(name) === COLLAPSED
  } catch {
    // Storage may be blocked; the section then simply starts open.
    return false
  }
}

function storeCollapsed(name: string, collapsed: boolean) {
  try {
    if (collapsed) {
      localStorage.setItem(name, COLLAPSED)
    } else {
      localStorage.removeItem(name)
    }
  } catch {
    // Remembering is a convenience; the section still works without it.
  }
}

interface Props {
  /** The page the section belongs to, such as `recurring`. */
  area: string
  /** Names the stored state within the area; must not contain private data. */
  storageKey: string
  title: string
  count: number
  children: ReactNode
}

/** A section whose content can be hidden behind its heading. */
export default function CollapsibleSection({
  area,
  storageKey,
  title,
  count,
  children,
}: Props) {
  const contentId = useId()
  const name = storageName(area, storageKey)
  const [expanded, setExpanded] = useState(() => !storedCollapsed(name))

  function toggle() {
    storeCollapsed(name, expanded)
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
          {t('section.title', { title, count })}
        </Button>
      </Typography>
      <Collapse in={expanded} id={contentId} unmountOnExit>
        <Stack spacing={1}>{children}</Stack>
      </Collapse>
    </Stack>
  )
}
