'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure presentation component rendering the list of server backup history cards.
 * JA: サーバーバックアップ履歴カードの一覧を表示するプレゼンテーションコンポーネント。
 */
import { Archive, Download, Lock } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import { formatBytes } from '@/lib/utils'
import { Backup } from '@/types'

/**
 * EN: Computes a unique React key for a single backup card.
 * JA: バックアップカード 1 件に対する一意な React key を生成します。
 */
export function backupCardKey(backup: Backup): string {
  if (backup.id) return `id:${backup.id}`
  if (backup.path) return `path:${backup.path}`
  return `name:${backup.profile_id || ''}:${backup.name}`
}

/**
 * EN: Props for BackupHistoryList component.
 * JA: BackupHistoryList コンポーネントのプロパティ定義。
 */
interface Props {
  loading: boolean
  backups: Backup[]
  resolveProfileName: (rawName?: string | null, fallback?: string) => string
  onDownload: (backup: Backup) => void
  onRestore: (backup: Backup) => void
  onDelete: (backup: Backup) => void
  downloadingPath: string | null
  /**
   * EN: Whether restore action button is permitted.
   * JA: リストア操作ボタンの表示権限。
   */
  canRestore?: boolean
  /**
   * EN: Whether delete action button is permitted.
   * JA: 削除操作ボタンの表示権限。
   */
  canDelete?: boolean
}

export default function BackupHistoryList({
  loading, backups, resolveProfileName,
  onDownload, onRestore, onDelete, downloadingPath,
  canRestore = true, canDelete = true,
}: Props) {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()

  if (loading) return <LoadingSpinner className="py-10" />

  if (backups.length === 0) {
    return (
      <div className="py-16 text-center text-gray-400">
        <Archive size={48} className="mx-auto mb-3 opacity-30" />
        {t('backup.no_backups')}
      </div>
    )
  }

  return (
    <div className="space-y-3">
      {backups.map((backup) => (
        <div
          key={backupCardKey(backup)}
          className="flex flex-col gap-3 rounded-[28px] bg-pastel-blue/10 p-3 transition-colors hover:bg-pastel-blue/15 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:p-4 dark:bg-dream-surface dark:hover:bg-dream-surface/80"
        >
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <p className="truncate font-black text-gray-700 dark:text-white">{backup.name}</p>
              {backup.is_encrypted && (
                <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-pastel-purple/30 px-2 py-0.5 text-[10px] font-black text-purple-700 dark:bg-dream-neon-purple/20 dark:text-dream-neon-purple">
                  <Lock size={10} />
                  {t('backup.encrypted_badge')}
                </span>
              )}
            </div>
            <p className="truncate text-xs text-gray-400">
              {resolveProfileName(backup.profile_name)}
              {' · '}
              {formatDateTZ(backup.created_at)}
              {' · '}
              {formatBytes(backup.size_bytes)}
              {backup.status && backup.status !== 'done' && (
                <>{' · '}
                  <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-black text-amber-700 dark:bg-amber-500/20 dark:text-amber-200">
                    {t(`backup.status.${backup.status}`) || backup.status}
                  </span>
                </>
              )}
            </p>
            <div className="mt-2 space-y-1 text-[11px] text-gray-400">
              <p className="flex flex-col sm:flex-row sm:items-baseline sm:gap-2">
                <span className="font-black shrink-0">{t('backup.checksum_md5')}:</span>
                <span className="font-mono break-all">{backup.checksum_md5 || '-'}</span>
              </p>
              <p className="flex flex-col sm:flex-row sm:items-baseline sm:gap-2">
                <span className="font-black shrink-0">{t('backup.checksum_sha256')}:</span>
                <span className="font-mono break-all">{backup.checksum_sha256 || '-'}</span>
              </p>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2 sm:flex sm:shrink-0 sm:flex-nowrap sm:items-center sm:gap-2">
            <button
              onClick={() => onDownload(backup)}
              disabled={downloadingPath === backup.path}
              className="rounded-2xl bg-emerald-50 px-3 py-2.5 text-xs font-black text-emerald-600 transition hover:bg-emerald-100 disabled:opacity-50 sm:px-4 sm:py-2 sm:text-sm dark:bg-emerald-500/10 dark:text-emerald-300"
            >
              <Download size={14} className="mr-1 inline" />
              {downloadingPath === backup.path ? t('common.loading') : t('backup.download')}
            </button>
            {/* EN: Restore and delete buttons rendered only when permitted. JA: 権限を保持している場合のみリストアおよび削除ボタンを表示。 */}
            {canRestore && (
              <button
                onClick={() => onRestore(backup)}
                className="rounded-2xl bg-blue-50 px-3 py-2.5 text-xs font-black text-blue-600 transition hover:bg-blue-100 sm:px-4 sm:py-2 sm:text-sm dark:bg-blue-500/10 dark:text-blue-300"
              >
                {t('backup.restore')}
              </button>
            )}
            {canDelete && (
              <button
                onClick={() => onDelete(backup)}
                className="rounded-2xl bg-red-50 px-3 py-2.5 text-xs font-black text-red-500 transition hover:bg-red-100 sm:px-4 sm:py-2 sm:text-sm dark:bg-red-500/10 dark:text-red-300"
              >
                {t('backup.delete')}
              </button>
            )}
          </div>
        </div>
      ))}
    </div>
  )
}
