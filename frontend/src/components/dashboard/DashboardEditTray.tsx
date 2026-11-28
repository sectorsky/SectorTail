'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Edit-mode tray presenting disabled widgets as clickable chips to re-add them onto the dashboard.
 * JA: ダッシュボード編集モード中に非表示ウィジェットをワンクリック追加できるトレイコンポーネント。
 */

import { Plus } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { DashboardLayoutItem, DashboardWidgetId } from '@/types'

interface DashboardEditTrayProps {
  hiddenWidgets: DashboardLayoutItem[]
  disabled: boolean
  onAddWidget: (id: DashboardWidgetId) => void
}

/**
 * EN: Render hidden widget chips during dashboard layout customization.
 * JA: 非表示中のウィジェット一覧チップを描画し、編集中のダッシュボードへ追加できるようにする。
 */
export default function DashboardEditTray({
  hiddenWidgets,
  disabled,
  onAddWidget,
}: DashboardEditTrayProps) {
  const { t } = useI18n()

  if (hiddenWidgets.length === 0) return null

  return (
    <div className="rounded-2xl p-4 bg-pastel-purple/15 dark:bg-dream-surface/70 border border-pastel-purple/40 dark:border-dream-border shadow-xs space-y-2.5">
      <p className="text-xs font-black text-gray-600 dark:text-gray-300">
        {t('dashboard.tray_title')}
      </p>
      <div className="flex flex-wrap gap-2">
        {hiddenWidgets.map((item) => (
          <button
            key={item.id}
            type="button"
            disabled={disabled}
            onClick={() => onAddWidget(item.id)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white dark:bg-dream-bg border border-pastel-purple/50 dark:border-dream-border text-xs font-bold text-gray-700 dark:text-gray-200 hover:bg-pastel-purple/25 dark:hover:bg-dream-surface shadow-xs transition-colors disabled:opacity-50"
          >
            <Plus size={13} className="text-gray-500 dark:text-dream-neon-purple" />
            <span>{t(`dashboard.widget_${item.id}`)}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
