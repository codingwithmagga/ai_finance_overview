import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Pagination, { type PaginationProps } from '@mui/material/Pagination'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState, type FormEvent } from 'react'

import { t } from '../i18n'
import Select from '../imports/Select'
import { PAGE_SIZES } from './pageSize'

interface Props {
  page: number
  pages: number
  pageSize: number
  onPage: (page: number) => void
  /** The caller goes back to the first page, since the old one may be gone. */
  onPageSize: (pageSize: number) => void
}

const itemLabel: PaginationProps['getItemAriaLabel'] = (type, page) => {
  switch (type) {
    case 'first':
      return t('page.first')
    case 'last':
      return t('page.last')
    case 'previous':
      return t('page.previous')
    case 'next':
      return t('page.next')
    default:
      return t('page.number', { page: page ?? '' })
  }
}

export default function Pager({
  page,
  pages,
  pageSize,
  onPage,
  onPageSize,
}: Props) {
  const [target, setTarget] = useState('')
  const [invalid, setInvalid] = useState(false)

  function jump(event: FormEvent) {
    event.preventDefault()
    const wanted = Number(target)
    if (!/^\d+$/.test(target.trim()) || wanted < 1 || wanted > pages) {
      setInvalid(true)
      return
    }
    setInvalid(false)
    setTarget('')
    onPage(wanted)
  }

  return (
    <Stack
      direction="row"
      spacing={2}
      useFlexGap
      sx={{ alignItems: 'center', flexWrap: 'wrap' }}
    >
      <Pagination
        page={page}
        count={pages}
        showFirstButton
        showLastButton
        aria-label={t('page.navigation')}
        getItemAriaLabel={itemLabel}
        onChange={(_, next) => onPage(next)}
      />
      <Typography>{t('tx.page', { page, pages })}</Typography>
      <Stack
        component="form"
        direction="row"
        spacing={1}
        noValidate
        onSubmit={jump}
        sx={{ alignItems: 'flex-start' }}
      >
        <TextField
          label={t('page.jump')}
          size="small"
          value={target}
          error={invalid}
          helperText={invalid ? t('page.jump.invalid', { pages }) : undefined}
          onChange={(event) => setTarget(event.target.value)}
          slotProps={{
            htmlInput: { inputMode: 'numeric', min: 1, max: pages },
          }}
          sx={{ width: '9rem' }}
        />
        {/* As high as the small field beside it, not as a default button. */}
        <Button type="submit" variant="outlined" sx={{ height: 40 }}>
          {t('page.jump.go')}
        </Button>
      </Stack>
      <Box sx={{ width: '10rem' }}>
        <Select
          size="small"
          label={t('page.size')}
          value={String(pageSize)}
          onChange={(value) => onPageSize(Number(value))}
        >
          {PAGE_SIZES.map((size) => (
            <option key={size} value={size}>
              {size}
            </option>
          ))}
        </Select>
      </Box>
    </Stack>
  )
}
