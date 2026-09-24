'use client'
/**
 * バックアップ履歴一覧の純粋プレゼンテーションコンポーネント。
 *
 * 旧 ``app/servers/[id]/backup/page.tsx`` のうち、履歴カード表示部分を
 * 切り出した。 page 側を 300 行程度に収めるための分割であり、ロジックは
 * 一切持たない (= state も API call も無し)。
 *
 * 不具合修正 (履歴の上書き・重複表示) との関係:
 *   * React の key は ``backupCardKey(backup)`` を経由して
 *     ``backup.id`` (UUID) を最優先に用いる。
 *   * バックエンドが「1 ``Backup`` row = 1 履歴カード」 で返すように
 *     なったため、このコンポーネントが受け取る ``backups`` 配列の中で
 *     ``backup.id`` が衝突する経路は存在しない (= 既存カードを意図せず
 *     置き換えるリスクが無い)。
 *   * 並びは呼び出し側で ``created_at DESC`` 済みの想定。
 */
import { Archive, Download } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import LoadingSpinner from '@/components/LoadingSpinner'
import { formatBytes } from '@/lib/utils'
import { Backup } from '@/types'

/**
 * バックアップカード 1 件の React key。
 * バックエンドが集約しなくなったため、 ``backup.id`` (UUID) が
 * カード単位で必ず一意になる。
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
  onDelete: (path: string) => void
  downloadingPath: string | null
  /** [今回追加] 権限: false なら該当ボタンを非表示にする。 */
  canRestore?: boolean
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
          className="flex flex-col gap-3 rounded-[28px] bg-pastel-blue/10 p-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:p-4 dark:bg-dream-surface"
        >
          <div className="min-w-0 flex-1">
            <p className="truncate font-black text-gray-700 dark:text-white">{backup.name}</p>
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
          <div className="grid grid-cols-3 gap-2 sm:flex sm:flex-wrap sm:items-center sm:gap-2">
            <button
              onClick={() => onDownload(backup)}
              disabled={downloadingPath === backup.path}
              className="rounded-2xl bg-emerald-50 px-3 py-3 text-xs font-black text-emerald-600 transition hover:bg-emerald-100 disabled:opacity-50 sm:px-4 sm:text-sm dark:bg-emerald-500/10 dark:text-emerald-300"
            >
              <Download size={14} className="mr-1 inline" />
              {downloadingPath === backup.path ? t('common.loading') : t('backup.download')}
            </button>
            {/* [今回追加] リストアは server.backup.restore、削除は server.backup.delete 権限保持時のみ表示 */}
            {canRestore && (
              <button
                onClick={() => onRestore(backup)}
                className="rounded-2xl bg-blue-50 px-3 py-3 text-xs font-black text-blue-600 transition hover:bg-blue-100 sm:px-4 sm:text-sm dark:bg-blue-500/10 dark:text-blue-300"
              >
                {t('backup.restore')}
              </button>
            )}
            {canDelete && (
              <button
                onClick={() => onDelete(backup.path)}
                className="rounded-2xl bg-red-50 px-3 py-3 text-xs font-black text-red-500 transition hover:bg-red-100 sm:px-4 sm:text-sm dark:bg-red-500/10 dark:text-red-300"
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
