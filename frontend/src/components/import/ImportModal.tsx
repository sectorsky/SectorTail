'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dialog for bringing in a server that already exists. It first asks where the files are, then opens the matching
 *     form. An upload that is still in progress is shown directly.
 * JA: すでにあるサーバーを取り込むダイアログ。最初にファイルの場所を尋ね、それに合う入力欄を開く。
 *     アップロードの途中であれば、質問を省いてその続きを表示する。
 */
import { useEffect, useState } from 'react'
import { ArrowLeft, FileArchive, FolderUp, HardDrive } from 'lucide-react'
import toast from 'react-hot-toast'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Dialog from '@/components/ui/Dialog'
import { useI18n } from '@/contexts/I18nContext'
import { setImportDialogOpen } from '@/lib/import/folderUpload'
import ImportLocalTab from './ImportLocalTab'
import ImportUploadTab from './ImportUploadTab'
import { useImportUpload } from './useImportUpload'

interface Props {
  onClose: () => void
  onImported: () => void
}

type Way = 'archive' | 'folder' | 'local'
const WAYS = [
  { key: 'archive', icon: FileArchive },
  { key: 'folder', icon: FolderUp },
  { key: 'local', icon: HardDrive },
] as const

export default function ImportModal({ onClose, onImported }: Props) {
  const { t } = useI18n()
  const [way, setWay] = useState<Way | null>(null)
  const uploadState = useImportUpload({ onClose, onImported })
  const uploading = Boolean(uploadState.sessionId || uploadState.unfinished) || uploadState.folder.phase !== 'idle'
  const current = uploading && way !== 'local' ? uploadState.kind : way

  useEffect(() => {
    setImportDialogOpen(true)
    return () => setImportDialogOpen(false)
  }, [])

  const choose = (next: Way) => {
    if (next !== 'local') uploadState.setKind(next)
    setWay(next)
  }

  const handleClose = () => {
    if (uploadState.sendingArchive) toast.success(t('import.bg_continue_toast'))
    onClose()
  }

  return (
    <Dialog
      open
      onClose={handleClose}
      closeOnBackdrop={false}
      size="lg"
      title={current ? t(`import.way_${current}`) : t('import.question')}
    >
      {!current ? (
        <div className="grid gap-3">
          {WAYS.map(({ key, icon: Icon }) => (
            <ChoiceCard
              key={key}
              onSelect={() => choose(key)}
              title={t(`import.way_${key}`)}
              description={t(`import.way_${key}_desc`)}
              icon={<Icon size={26} className="text-blue-600 dark:text-dream-neon-blue" />}
            />
          ))}
        </div>
      ) : (
        <div className="space-y-4">
          {(!uploading || current === 'local') && (
            <button type="button" onClick={() => setWay(null)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
              <ArrowLeft size={16} aria-hidden="true" /> {t('import.choose_again')}
            </button>
          )}
          {current === 'local' ? <ImportLocalTab onClose={onClose} onImported={onImported} /> : (
            <ImportUploadTab state={uploadState} onUseLocal={() => setWay('local')} onClose={handleClose} />
          )}
        </div>
      )}
    </Dialog>
  )
}
