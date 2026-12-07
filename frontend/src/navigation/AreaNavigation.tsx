import Box from '@mui/material/Box'
import Divider from '@mui/material/Divider'
import List from '@mui/material/List'
import ListItem from '@mui/material/ListItem'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemText from '@mui/material/ListItemText'
import ListSubheader from '@mui/material/ListSubheader'
import { Fragment, useId } from 'react'

import { t } from '../i18n'
import { AREA_GROUPS, type Area, type AreaGroup } from './areas'

// Group headings read as labels, not as entries: small capitals, bold, muted.
const groupHeadingStyle = {
  typography: 'overline',
  fontWeight: 700,
  letterSpacing: '0.1em',
  lineHeight: 2.5,
  color: 'text.secondary',
  bgcolor: 'transparent',
} as const

interface Props {
  area: Area
  onSelect: (area: Area) => void
}

export default function AreaNavigation({ area, onSelect }: Props) {
  return (
    <Box component="nav" aria-label={t('nav.label')} sx={{ py: 1 }}>
      {AREA_GROUPS.map((group, index) => (
        <Fragment key={group.label ?? 'start'}>
          {index > 0 && <Divider />}
          <AreaList group={group} area={area} onSelect={onSelect} />
        </Fragment>
      ))}
    </Box>
  )
}

function AreaList({ group, area, onSelect }: Props & { group: AreaGroup }) {
  const headingId = useId()

  return (
    <List
      dense
      aria-labelledby={group.label && headingId}
      subheader={
        group.label && (
          <ListSubheader
            id={headingId}
            component="div"
            disableSticky
            sx={groupHeadingStyle}
          >
            {t(group.label)}
          </ListSubheader>
        )
      }
    >
      {group.areas.map((entry) => {
        const selected = entry.area === area
        return (
          <ListItem key={entry.area} disablePadding>
            <ListItemButton
              selected={selected}
              sx={group.label ? { pl: 3 } : undefined}
              aria-current={selected ? 'page' : undefined}
              onClick={() => onSelect(entry.area)}
            >
              <ListItemText primary={t(entry.label)} />
            </ListItemButton>
          </ListItem>
        )
      })}
    </List>
  )
}
