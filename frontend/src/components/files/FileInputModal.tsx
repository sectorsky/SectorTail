'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dialog with one text field, used for new items, renaming, archives, and permissions.
 * JA: 入力欄が 1 つのダイアログ。新しい項目、名前の変更、圧縮と展開、アクセス権の変更で使う。
 */
import { useId, useState } from 'react'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SegmentedTabs from '@/components/ui/SegmentedTabs'

export type FileInputModalConfig =
  | { mode: 'new_file'; currentPath: string }
  | { mode: 'new_folder'; currentPath: string }
  | { mode: 'rename'; path: string; name: string }
  | { mode: 'compress'; paths: string[]; currentPath: string }
  | { mode: 'extract'; path: string }
  | { mode: 'chmod'; path: string }

type ArchiveFormat = 'zip' | 'tar.gz'

interface FileInputModalProps {
  config: FileInputModalConfig
  busy: boolean
  t: (key: string, params?: Record<string, string | number>) => string
  onClose: () => void
  onSubmit: (value: string, extra?: { format?: ArchiveFormat }) => Promise<void> | void
}

const CHMOD_PRESETS = ['0644', '0755', '0600'] as const

function initialValue(config: FileInputModalConfig): string {
  if (config.mode === 'compress') return 'archive.zip'
  if (config.mode === 'chmod') return '0644'
  return config.mode === 'rename' ? config.name : ''
}

export default function FileInputModal({ config, busy, t, onClose, onSubmit }: FileInputModalProps) {
  const formId = useId()
  const [value, setValue] = useState(() => initialValue(config))
  const [format, setFormat] = useState<ArchiveFormat>('zip')
  const { mode } = config
  const trimmed = value.trim()
  const canSubmit = mode === 'extract' || (trimmed !== '' && !(mode === 'rename' && trimmed === config.name))

  const changeFormat = (next: ArchiveFormat) => {
    setFormat(next)
    setValue((current) => `${current.replace(/\.(zip|tar\.gz|tgz)$/i, '') || 'archive'}.${next}`)
  }

  return (
    <Dialog
      open
      onClose={() => { if (!busy) onClose() }}
      closeOnBackdrop={false}
      size="sm"
      title={t(`files.dialog_${mode}`)}
      description={(mode === 'extract' || mode === 'chmod') && <span className="break-all">{config.path}</span>}
      footer={(
        <>
          <button type="button" disabled={busy} onClick={onClose} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={!canSubmit || busy} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t(`files.dialog_${mode}_submit`)}</button>
        </>
      )}
    >
      <form
        id={formId}
        onSubmit={(event) => {
          event.preventDefault()
          if (canSubmit && !busy) void onSubmit(trimmed, mode === 'compress' ? { format } : undefined)
        }}
        className="space-y-4"
      >
        {mode === 'compress' && (
          <SegmentedTabs label={t('files.archive_format')} value={format} onChange={changeFormat} options={[{ key: 'zip', label: 'ZIP' }, { key: 'tar.gz', label: 'TAR.GZ' }]} className="w-full" />
        )}
        <Field label={t(`files.dialog_${mode}_label`)} hint={(mode === 'extract' || mode === 'chmod') && t(`files.dialog_${mode}_hint`)}>
          <input autoFocus value={value} onChange={(event) => setValue(event.target.value)} className={INPUT_CLASS} />
        </Field>
        {mode === 'chmod' && (
          <div className="flex flex-wrap gap-2">
            {CHMOD_PRESETS.map((preset) => <button key={preset} type="button" onClick={() => setValue(preset)} className="btn-plain min-h-10 px-3.5 tabular-nums text-sm">{preset}</button>)}
          </div>
        )}
      </form>
    </Dialog>
  )
}
