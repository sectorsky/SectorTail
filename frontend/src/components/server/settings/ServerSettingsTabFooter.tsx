'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Compact right-aligned floating action bar for tab saving, dirty badge, discard control, and permission hint.
 * JA: 余白カードを廃した、保存・未保存バッジ・破棄ボタン・権限案内のコンパクト右寄せアクションバー。
 */

import { Lock, RotateCcw, Save } from 'lucide-react'
import { PuffySpinnerVisual } from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  isDirty: boolean
  saving: boolean
  canSave: boolean
  saveLabel: string
  permissionMessageKey?: string
  onSave: () => void
  onDiscard: () => void
}

export default function ServerSettingsTabFooter({
  isDirty,
  saving,
  canSave,
  saveLabel,
  permissionMessageKey = 'server_settings.permission_update_required',
  onSave,
  onDiscard,
}: Props) {
  const { t } = useI18n()

  // EN: Keep read-only permission notices inline without sticky floating overlap.
  // JA: 保存権限がない場合はスクロール追従を行わず、控えめなインライン権限ピルのみを表示する。
  if (!canSave) {
    return (
      <div className="flex justify-start">
        <div className="inline-flex items-center gap-2 px-4 py-2.5 rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/85 dark:bg-dream-surface/85 text-xs font-semibold text-gray-500 dark:text-gray-400 shadow-sm">
          <Lock size={14} className="text-pastel-blue shrink-0" />
          <span>{t(permissionMessageKey)}</span>
        </div>
      </div>
    )
  }

  return (
    <div className="sticky bottom-tabbar z-20 lg:bottom-4 flex justify-end pointer-events-none">
      <div
        className={
          isDirty
            ? 'pointer-events-auto w-fit max-w-full rounded-2xl bg-white/95 dark:bg-dream-surface/95 backdrop-blur-md border-2 border-pastel-pink/55 dark:border-dream-neon-pink/45 shadow-puffy-pink dark:shadow-puffy-dark px-3.5 py-2.5 flex flex-wrap items-center justify-end gap-2.5'
            : 'pointer-events-auto w-fit'
        }
      >
        {isDirty && (
          <>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold bg-pastel-pink/25 text-gray-800 border border-pastel-pink/50 dark:bg-dream-neon-pink/20 dark:text-white dark:border-dream-neon-pink/40">
              <span className="w-1.5 h-1.5 rounded-full bg-pastel-pink dark:bg-dream-neon-pink animate-pulse" />
              {t('server_settings.tab_unsaved_badge')}
            </span>
            <button
              type="button"
              onClick={onDiscard}
              disabled={saving}
              className="px-3.5 py-2 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white/80 dark:bg-dream-bg/70 text-xs font-bold text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 dark:hover:bg-dream-surface flex items-center gap-1.5 transition disabled:opacity-50"
            >
              <RotateCcw size={14} />
              <span>{t('server_settings.discard_changes')}</span>
            </button>
          </>
        )}

        <button
          type="button"
          onClick={onSave}
          disabled={saving}
          className="btn-puffy shadow-puffy dark:shadow-puffy-dark px-5 py-2.5 text-sm font-black text-gray-700 dark:text-dream-bg flex items-center gap-2 disabled:opacity-50"
        >
          {saving ? <PuffySpinnerVisual sizeClass="w-4 h-4" /> : <Save size={16} />}
          <span>{saving ? t('server_settings.saving') : saveLabel}</span>
        </button>
      </div>
    </div>
  )
}
