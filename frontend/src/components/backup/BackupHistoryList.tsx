'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Saved backups, newest first. Each row leads with when it was made and offers going back to it; downloading,
 *     deleting, and the checksums are in its menu.
 * JA: 保存済みのバックアップを新しい順に並べる。各行は保存した日時を先頭に示し、「元に戻す」を主な操作とする。
 *     ダウンロード・削除・チェックサムはメニューにまとめる。
 */
import { useState } from 'react'
import { Download, FileCheck2, Lock, RotateCcw, Trash2 } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import ActionMenu from '@/components/ui/ActionMenu'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { formatBytes } from '@/lib/utils'
import type { Backup } from '@/types'

/**
 * EN: Computes a unique React key for a single backup card.
 * JA: バックアップカード 1 件に対する一意な React key を生成します。
 */
export function backupCardKey(backup: Backup): string {
  if (backup.id) return `id:${backup.id}`
  if (backup.path) return `path:${backup.path}`
  return `name:${backup.profile_id || ''}:${backup.name}`
}

interface Props {
  loading: boolean
  backups: Backup[]
  resolveProfileName: (rawName?: string | null, fallback?: string) => string
  onDownload: (backup: Backup) => void
  onRestore: (backup: Backup) => void
  onDelete: (backup: Backup) => void
  downloadingPath: string | null
  canRestore?: boolean
  canDelete?: boolean
}

export default function BackupHistoryList({ loading, backups, resolveProfileName, onDownload, onRestore, onDelete, downloadingPath, canRestore = true, canDelete = true }: Props) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [openKey, setOpenKey] = useState<string | null>(null)

  if (loading) return <LoadingSpinner className="py-10" />
  if (backups.length === 0) return <p className="py-6 text-center text-sm font-semibold text-gray-600 dark:text-gray-300">{t('backup.no_backups')}</p>

  return (
    <ul className="space-y-2.5">
      {backups.map((backup) => {
        const key = backupCardKey(backup)
        const downloading = downloadingPath === backup.path
        return (
          <li key={key} className="rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
            <div className="flex flex-wrap items-center gap-3">
              <div className="min-w-0 flex-1 basis-56">
                <p className="flex flex-wrap items-center gap-x-2.5 text-base font-extrabold text-gray-800 dark:text-white">
                  {formatDateTZ(backup.created_at)}
                  {backup.status && backup.status !== 'done' && (
                    <span className="rounded-full bg-amber-100 px-2.5 text-xs font-black leading-6 text-amber-800 dark:bg-amber-500/20 dark:text-amber-200">{t(`backup.status.${backup.status}`)}</span>
                  )}
                  {backup.is_encrypted && (
                    <span className="inline-flex items-center gap-1 text-sm font-bold text-purple-700 dark:text-dream-neon-purple"><Lock size={14} aria-hidden="true" /> {t('backup.encrypted_badge')}</span>
                  )}
                </p>
                <p className="break-all text-sm text-gray-600 dark:text-gray-300">
                  {[resolveProfileName(backup.profile_name), formatBytes(backup.size_bytes), backup.name].filter(Boolean).join(t('ui.list_separator'))}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {canRestore && (
                  <button type="button" onClick={() => onRestore(backup)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
                    <RotateCcw size={16} aria-hidden="true" /> {t('backup.restore')}
                  </button>
                )}
                <ActionMenu
                  items={[
                    { key: 'download', label: downloading ? t('common.loading') : t('backup.download'), icon: Download, onSelect: () => onDownload(backup), disabled: downloading },
                    { key: 'checksum', label: t('backup.show_checksums'), icon: FileCheck2, checked: openKey === key, onSelect: () => setOpenKey(openKey === key ? null : key) },
                    { key: 'delete', label: t('backup.delete'), icon: Trash2, danger: true, onSelect: () => onDelete(backup), hidden: !canDelete },
                  ]}
                />
              </div>
            </div>
            {openKey === key && (
              <dl className="mt-3 space-y-1 border-t border-pastel-blue/40 pt-3 text-xs text-gray-600 dark:border-dream-border dark:text-gray-300">
                {[['backup.checksum_md5', backup.checksum_md5], ['backup.checksum_sha256', backup.checksum_sha256]].map(([label, value]) => (
                  <div key={label} className="flex flex-wrap gap-x-2">
                    <dt className="font-bold">{t(label as string)}</dt>
                    <dd className="break-all font-mono">{value || '—'}</dd>
                  </div>
                ))}
              </dl>
            )}
          </li>
        )
      })}
    </ul>
  )
}
