import Button from '@mui/material/Button'
import Collapse from '@mui/material/Collapse'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useId, useState, type ReactNode } from 'react'

import { t } from './i18n'

// Only the open or closed state is kept, never anything about the content.
const COLLAPSED = '1'
const EXPANDED = '0'

const VARIANTS = { h2: 'h5', h3: 'h6', h4: 'subtitle1' } as const

function storageName(area: string, key: string): string {
  return `finance-overview.${area}.collapsed.${key}`
}

function storedCollapsed(name: string, fallback: boolean): boolean {
  try {
    const stored = localStorage.getItem(name)
    if (stored === COLLAPSED) return true
    if (stored === EXPANDED) return false
    return fallback
  } catch {
    // Storage may be blocked; the section then starts as it would at first.
    return fallback
  }
}

function storeCollapsed(name: string, collapsed: boolean, fallback: boolean) {
  try {
    if (collapsed === fallback) {
      localStorage.removeItem(name)
    } else {
      localStorage.setItem(name, collapsed ? COLLAPSED : EXPANDED)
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
  /** Shown after the title; leave out where a count says nothing. */
  count?: number
  /** Whether the section starts closed until the user opens it. */
  initiallyCollapsed?: boolean
  /** The heading level, so that the section fits into the page outline. */
  level?: keyof typeof VARIANTS
  children: ReactNode
}

/** A section whose content can be hidden behind its heading. */
export default function CollapsibleSection({
  area,
  storageKey,
  title,
  count,
  initiallyCollapsed = false,
  level = 'h2',
  children,
}: Props) {
  const contentId = useId()
  const name = storageName(area, storageKey)
  const [expanded, setExpanded] = useState(
    () => !storedCollapsed(name, initiallyCollapsed),
  )

  function toggle() {
    storeCollapsed(name, expanded, initiallyCollapsed)
    setExpanded(!expanded)
  }

  return (
    <Stack spacing={1}>
      <Typography variant={VARIANTS[level]} component={level}>
        <Button
          onClick={toggle}
          aria-expanded={expanded}
          // The content is unmounted while collapsed; never point at nothing.
          aria-controls={expanded ? contentId : undefined}
          color="inherit"
          startIcon={<span aria-hidden>{expanded ? '▾' : '▸'}</span>}
          sx={{ font: 'inherit', textTransform: 'none', px: 0.5, ml: -0.5 }}
        >
          {count === undefined ? title : t('section.title', { title, count })}
        </Button>
      </Typography>
      <Collapse in={expanded} id={contentId} unmountOnExit>
        <Stack spacing={1}>{children}</Stack>
      </Collapse>
    </Stack>
  )
}
