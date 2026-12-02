import Button from '@mui/material/Button'
import CircularProgress from '@mui/material/CircularProgress'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useCallback, useRef, useState } from 'react'

import { listAccounts, listCoverage } from '../api/accounts'
import { listProfiles } from '../api/csv'
import { listImports, type ImportBatch } from '../api/imports'
import { t } from '../i18n'
import { useRequest } from '../useRequest'
import AccountOverview from './AccountOverview'
import CsvProfiles from './CsvProfiles'
import ErrorAlert from './ErrorAlert'
import FileCard from './FileCard'
import FileDrop from './FileDrop'
import ImportHistory from './ImportHistory'

interface Added {
  key: number
  file: File
  imported?: ImportBatch
}

export default function ImportPage() {
  // Counts up whenever stored data may have changed.
  const [revision, setRevision] = useState(0)
  const [files, setFiles] = useState<Added[]>([])
  const nextKey = useRef(0)
  const dataChanged = useCallback(() => setRevision((r) => r + 1), [])

  const load = useCallback(
    async (signal: AbortSignal) => {
      // Loaded again after every change.
      void revision
      const [accounts, coverage, imports, profiles] = await Promise.all([
        listAccounts(signal),
        listCoverage(signal),
        listImports(signal),
        listProfiles(signal),
      ])
      return { accounts, coverage, imports, profiles }
    },
    [revision],
  )
  const overview = useRequest(load)

  function add(added: File[]) {
    const keyed = added.map((file) => ({ key: nextKey.current++, file }))
    setFiles((previous) => [...previous, ...keyed])
  }

  function remember(key: number, imported: ImportBatch) {
    setFiles((previous) =>
      previous.map((f) => (f.key === key ? { ...f, imported } : f)),
    )
  }

  // A card must not go on saying that its file is imported. Removed at once,
  // because the database may give the number to a later import.
  function forget(importId: number) {
    setFiles((previous) => previous.filter((f) => f.imported?.id !== importId))
  }

  return (
    <Stack spacing={4}>
      <FileDrop onFiles={add} />
      {files.length > 0 && (
        <Stack spacing={2}>
          <Typography variant="h5" component="h2">
            {t('files.heading')}
          </Typography>
          {files.map(({ key, file, imported }) => (
            <FileCard
              key={key}
              file={file}
              imported={imported}
              onImported={(batch) => remember(key, batch)}
              accounts={overview.value?.accounts ?? []}
              profiles={overview.value?.profiles ?? []}
              revision={revision}
              onDataChanged={dataChanged}
              onRemove={() =>
                setFiles((previous) => previous.filter((f) => f.key !== key))
              }
            />
          ))}
        </Stack>
      )}
      {overview.error !== undefined && (
        <ErrorAlert
          subject={t('overview.failed')}
          error={overview.error}
          action={
            <Button color="inherit" onClick={dataChanged}>
              {t('overview.retry')}
            </Button>
          }
        />
      )}
      {overview.value ? (
        <>
          <AccountOverview
            accounts={overview.value.accounts}
            coverage={overview.value.coverage}
            onDataChanged={dataChanged}
          />
          <ImportHistory
            accounts={overview.value.accounts}
            imports={overview.value.imports}
            onUndone={forget}
            onDataChanged={dataChanged}
          />
          <CsvProfiles
            profiles={overview.value.profiles}
            onDataChanged={dataChanged}
          />
        </>
      ) : (
        overview.loading && (
          <CircularProgress aria-label={t('overview.loading')} />
        )
      )}
    </Stack>
  )
}
