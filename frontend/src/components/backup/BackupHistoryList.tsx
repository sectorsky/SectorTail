'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Saved backups, newest first. Each row leads with when it was made and offers going back to it; downloading,
 *     deleting, and the details are in its menu. A backup held locally offers sending it again first.
 * JA: 保存済みのバックアップを新しい順に並べる。各行は保存した日時を先頭に示し、「元に戻す」を主な操作とする。
 *     ダウンロード・削除・くわしい情報はメニューにまとめる。一時保管中のものは、送り直しを最初に示す。
 */
import { useState } from 'react'
import { Download, Info, Lock, RotateCcw, Send, Trash2 } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import BackupHistoryDetails from '@/components/backup/BackupHistoryDetails'
import ActionMenu from '@/components/ui/ActionMenu'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { placeName, sourcesOf } from '@/lib/restoreSource'
import { cn, formatBytes } from '@/lib/utils'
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

const WARN = 'bg-amber-100 text-amber-800 dark:bg-amber-500/20 dark:text-amber-200'
const INFO = 'bg-pastel-blue/40 text-gray-700 dark:bg-dream-neon-blue/15 dark:text-gray-100'

/** EN: What is special about a backup, if anything. JA: 通常のバックアップと違う点があれば、それを示す印。 */
function badgesOf(backup: Backup): { key: string; tone: string }[] {
  if (backup.is_held) return [{ key: 'backup.held_badge', tone: WARN }]
  return [
    ...(backup.status && backup.status !== 'done' ? [{ key: `backup.status.${backup.status}`, tone: WARN }] : []),
    ...(backup.status === 'done' && backup.failed_destinations?.length ? [{ key: 'backup.partial_badge', tone: WARN }] : []),
    ...(backup.purpose === 'pre_restore' ? [{ key: 'backup.pre_restore_badge', tone: INFO }] : []),
    ...(backup.delete_pending?.length ? [{ key: 'backup.delete_pending_badge', tone: WARN }] : []),
  ]
}

interface Props {
  loading: boolean
  backups: Backup[]
  resolveProfileName: (rawName?: string | null, fallback?: string) => string
  onDownload: (backup: Backup) => void
  onRestore: (backup: Backup) => void
  onDelete: (backup: Backup) => void
  onResend: (backup: Backup) => void
  onDiscard: (backup: Backup) => void
  downloadingPath: string | null
  fetching: { backupId: string; percent: number } | null
  canCreate?: boolean
  canRestore?: boolean
  canDelete?: boolean
}

export default function BackupHistoryList({ loading, backups, resolveProfileName, onDownload, onRestore, onDelete, onResend, onDiscard, downloadingPath, fetching, canCreate = true, canRestore = true, canDelete = true }: Props) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [openKey, setOpenKey] = useState<string | null>(null)

  if (loading) return <LoadingSpinner className="py-10" />
  if (backups.length === 0) return <p className="py-6 text-center text-sm font-medium text-gray-600 dark:text-gray-300">{t('backup.no_backups')}</p>

  return (
    <ul className="space-y-2.5">
      {backups.map((backup) => {
        const key = backupCardKey(backup)
        const downloading = downloadingPath === backup.path
        const percent = fetching && fetching.backupId === (backup.id ?? backup.path) ? fetching.percent : null
        const running = backup.status === 'running'
        const places = sourcesOf(backup).filter((source) => source.available !== false)
        const usable = !running && places.length > 0
        return (
          <li key={key} className="rounded-3xl surface-inset p-4">
            <div className="flex flex-wrap items-center gap-3">
              <div className="min-w-0 flex-1 basis-56">
                <p className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-base font-extrabold text-gray-800 dark:text-white">
                  {formatDateTZ(backup.created_at)}
                  {badgesOf(backup).map((badge) => (
                    <span key={badge.key} className={cn('rounded-full px-2.5 text-xs font-extrabold leading-6', badge.tone)}>{t(badge.key)}</span>
                  ))}
                  {backup.is_encrypted && (
                    <span className="inline-flex items-center gap-1 text-sm font-bold text-purple-700 dark:text-dream-neon-purple"><Lock size={14} aria-hidden="true" /> {t('backup.encrypted_badge')}</span>
                  )}
                </p>
                <p className="break-all text-sm text-gray-600 dark:text-gray-300">
                  {[resolveProfileName(backup.profile_name), backup.size_bytes > 0 && formatBytes(backup.size_bytes), places.map((source) => placeName(source, t)).join(t('ui.list_separator'))].filter(Boolean).join(t('ui.list_separator'))}
                </p>
                {percent !== null && <p aria-live="polite" className="text-sm font-bold text-blue-600 dark:text-dream-neon-blue">{t('backup.fetching_percent', { percent })}</p>}
              </div>
              <div className="flex max-w-full flex-wrap items-center gap-2">
                {backup.is_held && canCreate && (
                  <button type="button" onClick={() => onResend(backup)} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-4 text-sm">
                    <Send size={16} aria-hidden="true" /> {t('backup.held_resend')}
                  </button>
                )}
                {canRestore && usable && (
                  <button type="button" onClick={() => onRestore(backup)} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
                    <RotateCcw size={16} aria-hidden="true" /> {t('backup.restore')}
                  </button>
                )}
                {!running && (
                  <ActionMenu
                    items={[
                      { key: 'download', label: downloading ? t('common.loading') : t('backup.download'), icon: Download, onSelect: () => onDownload(backup), disabled: downloading, hidden: !usable },
                      { key: 'details', label: t('backup.show_details'), icon: Info, checked: openKey === key, onSelect: () => setOpenKey(openKey === key ? null : key) },
                      { key: 'discard', label: t('backup.held_discard'), icon: Trash2, danger: true, onSelect: () => onDiscard(backup), hidden: !canDelete || !backup.is_held },
                      { key: 'delete', label: t('backup.delete'), icon: Trash2, danger: true, onSelect: () => onDelete(backup), hidden: !canDelete || backup.is_held },
                    ]}
                  />
                )}
              </div>
            </div>
            {openKey === key && <BackupHistoryDetails backup={backup} />}
          </li>
        )
      })}
    </ul>
  )
}
