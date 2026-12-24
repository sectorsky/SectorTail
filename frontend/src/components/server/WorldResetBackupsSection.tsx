'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Saved pre-reset dimension backup archive list allowing operators to restore wiped dimensions safely.
 * JA: ディメンション初期化時に退避されたバックアップ ZIP 一覧を表示し、安全に復元できるコンポーネント。
 */

import { ArchiveRestore, RotateCcw } from 'lucide-react'

import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import type { WorldResetBackup } from '@/hooks/useWorldManagement'
import { formatDate, langToBcp47, translateKeySafe } from '@/lib/utils'

interface WorldResetBackupsSectionProps {
  backups: WorldResetBackup[]
  canWrite: boolean
  isRunning: boolean
  restoring: boolean
  restoreTarget: WorldResetBackup | null
  onRequestRestore: (backup: WorldResetBackup) => void
  onCancelRestore: () => void
  onConfirmRestore: () => void
}

/**
 * EN: Render stored pre-reset dimension backups with restore triggers and confirmation modal.
 * JA: 退避済みディメンションバックアップ一覧と復元確認モーダルを描画する。
 */
export default function WorldResetBackupsSection({
  backups,
  canWrite,
  isRunning,
  restoring,
  restoreTarget,
  onRequestRestore,
  onCancelRestore,
  onConfirmRestore,
}: WorldResetBackupsSectionProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const label = (dimension: string) => translateKeySafe(t, `world_manager.${dimension}`, dimension)

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <ArchiveRestore size={16} className="text-pastel-blue dark:text-dream-neon-blue" />
        <h3 className="text-xs font-black uppercase tracking-wider text-gray-500 dark:text-gray-400">
          {t('world_manager.reset_backups_title')}
        </h3>
      </div>

      {backups.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-pastel-blue/30 px-4 py-4 text-center text-xs font-semibold text-gray-400 dark:border-dream-border">
          {t('world_manager.reset_backups_empty')}
        </div>
      ) : (
        <div className="divide-y divide-pastel-blue/10 overflow-hidden rounded-2xl border border-pastel-blue/20 bg-white dark:divide-dream-border/30 dark:border-dream-border/50 dark:bg-dream-surface/20">
          {backups.map((b) => (
            <div key={b.filename} className="flex flex-wrap items-center justify-between gap-2 p-3">
              <div className="min-w-0 flex-1">
                <p className="truncate font-mono text-xs font-bold text-gray-800 dark:text-white">
                  {b.filename}
                </p>
                <p className="text-[11px] text-gray-500 dark:text-gray-400">
                  {label(b.dimension)} · {b.size_mb} MB · {formatDate(b.created_at, timezone, locale)}
                </p>
              </div>
              <button
                type="button"
                disabled={!canWrite || isRunning || restoring}
                onClick={() => onRequestRestore(b)}
                className="btn-puffy inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-gray-700 disabled:opacity-40 dark:text-white"
              >
                <RotateCcw size={13} />
                <span>{t('world_manager.restore_backup_btn')}</span>
              </button>
            </div>
          ))}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(restoreTarget)}
        tone="warning"
        title={t('world_manager.restore_backup_confirm_title')}
        description={
          restoreTarget
            ? t('world_manager.restore_backup_confirm_desc', {
                filename: restoreTarget.filename,
                dimension: label(restoreTarget.dimension),
              })
            : ''
        }
        confirmLabel={t('world_manager.restore_backup_btn')}
        loading={restoring}
        onCancel={onCancelRestore}
        onConfirm={onConfirmRestore}
      />
    </div>
  )
}
