'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: History of backups with optional filters, and adding a backup file made elsewhere.
 * JA: バックアップの履歴。必要なときだけ絞り込みを開き、ほかで作ったバックアップファイルの追加もここから行う。
 */
import { useMemo, useRef, useState, type ChangeEvent } from 'react'
import { History, ListFilter, Upload } from 'lucide-react'
import BackupHistoryList from '@/components/backup/BackupHistoryList'
import ActionMenu from '@/components/ui/ActionMenu'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import type { Backup, BackupProfile } from '@/types'

const FIELD =
  'min-h-11 w-full rounded-2xl border-2 border-line bg-white px-3 text-sm font-bold text-gray-800 dark:bg-dream-surface dark:text-white'
const EMPTY = { profile: '', storage: '', from: '', to: '' }

interface BackupHistorySectionProps {
  loading: boolean
  backups: Backup[]
  profiles: BackupProfile[]
  resolveProfileName: (rawName?: string | null, fallback?: string) => string
  canCreate: boolean
  canRestore: boolean
  canDelete: boolean
  uploading: boolean
  downloadingPath: string | null
  onUpload: (file: File) => void
  onDownload: (backup: Backup) => void
  onRestore: (backup: Backup) => void
  onDelete: (backup: Backup) => void
  onResend: (backup: Backup) => void
  onDiscard: (backup: Backup) => void
  fetching: { backupId: string; percent: number } | null
}

function inRange(createdAt: string, from: string, to: string): boolean {
  const at = new Date(createdAt)
  return !(from && at < new Date(`${from}T00:00:00`)) && !(to && at > new Date(`${to}T23:59:59`))
}

export default function BackupHistorySection({ loading, backups, profiles, resolveProfileName, canCreate, canRestore, canDelete, uploading, downloadingPath, fetching, onUpload, onDownload, onRestore, onDelete, onResend, onDiscard }: BackupHistorySectionProps) {
  const { t } = useI18n()
  const fileRef = useRef<HTMLInputElement>(null)
  const [filtering, setFiltering] = useState(false)
  const [filter, setFilter] = useState(EMPTY)

  const storages = useMemo(() => Array.from(new Set(backups.flatMap((backup) => backup.storage_types ?? []))).sort(), [backups])
  const visible = backups.filter((backup) =>
    (!filter.profile || backup.profile_id === filter.profile)
    && (!filter.storage || (backup.storage_types ?? []).includes(filter.storage))
    && inRange(backup.created_at, filter.from, filter.to))

  const toggleFilter = () => {
    if (filtering) setFilter(EMPTY)
    setFiltering(!filtering)
  }
  const pickFile = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (file) onUpload(file)
    event.target.value = ''
  }

  return (
    <SectionCard
      title={t('backup.history')}
      icon={History}
      actions={
        <>
          <input ref={fileRef} type="file" accept=".zip,.tar.gz,.tgz,.7z,.enc" className="hidden" onChange={pickFile} disabled={uploading} />
          <ActionMenu
            items={[
              { key: 'filter', label: t('backup.filter'), icon: ListFilter, checked: filtering, onSelect: toggleFilter },
              { key: 'upload', label: uploading ? t('common.loading') : t('backup.add_file'), icon: Upload, onSelect: () => fileRef.current?.click(), hidden: !canCreate, disabled: uploading },
            ]}
          />
        </>
      }
    >
      {filtering && (
        <div className="grid gap-3 rounded-3xl surface-inset p-4 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-sm font-bold text-gray-600 dark:text-gray-300">
            {t('backup.settings_title')}
            <select value={filter.profile} onChange={(event) => setFilter({ ...filter, profile: event.target.value })} className={`mt-1 ${FIELD}`}>
              <option value="">{t('backup.filter_all_profiles')}</option>
              {profiles.map((profile) => <option key={profile.id} value={profile.id}>{resolveProfileName(profile.name)}</option>)}
            </select>
          </label>
          <label className="text-sm font-bold text-gray-600 dark:text-gray-300">
            {t('backup.filter_storage')}
            <select value={filter.storage} onChange={(event) => setFilter({ ...filter, storage: event.target.value })} className={`mt-1 ${FIELD}`}>
              <option value="">{t('backup.source_filter_all')}</option>
              {storages.map((storage) => <option key={storage} value={storage}>{t(`backup.source_label_${storage}`)}</option>)}
            </select>
          </label>
          <label className="text-sm font-bold text-gray-600 dark:text-gray-300">
            {t('backup.filter_from')}
            <input type="date" value={filter.from} onChange={(event) => setFilter({ ...filter, from: event.target.value })} className={`mt-1 ${FIELD}`} />
          </label>
          <label className="text-sm font-bold text-gray-600 dark:text-gray-300">
            {t('backup.filter_to')}
            <input type="date" value={filter.to} onChange={(event) => setFilter({ ...filter, to: event.target.value })} className={`mt-1 ${FIELD}`} />
          </label>
        </div>
      )}
      <BackupHistoryList
        loading={loading}
        backups={visible}
        resolveProfileName={resolveProfileName}
        onDownload={onDownload}
        onRestore={onRestore}
        onDelete={onDelete}
        onResend={onResend}
        onDiscard={onDiscard}
        downloadingPath={downloadingPath}
        fetching={fetching}
        canCreate={canCreate}
        canRestore={canRestore}
        canDelete={canDelete}
      />
    </SectionCard>
  )
}
