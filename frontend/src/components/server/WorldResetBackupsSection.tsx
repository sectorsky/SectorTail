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
    <section className="space-y-3 border-t border-pastel-blue/40 pt-5 dark:border-dream-border">
      <h3 className="flex items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white"><ArchiveRestore size={18} aria-hidden="true" /> {t('world_manager.reset_backups_title')}</h3>

      {backups.length === 0 ? (
        <p className="text-sm text-gray-600 dark:text-gray-300">{t('world_manager.reset_backups_empty')}</p>
      ) : (
        <div className="space-y-2">
          {backups.map((b) => (
            <div key={b.filename} className="flex flex-wrap items-center justify-between gap-3 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
              <div className="min-w-0 flex-1">
                <p className="break-all font-mono text-sm font-bold text-gray-800 dark:text-white">
                  {b.filename}
                </p>
                <p className="text-sm text-gray-600 dark:text-gray-300">
                  {label(b.dimension)} · {b.size_mb} MB · {formatDate(b.created_at, timezone, locale)}
                </p>
              </div>
              <button
                type="button"
                disabled={!canWrite || isRunning || restoring}
                onClick={() => onRequestRestore(b)}
                className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50"
              >
                <RotateCcw size={16} />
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
    </section>
  )
}
