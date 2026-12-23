'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared banner listing pending automation execution confirmations with approve and reject controls.
 * JA: 承認待ちオートメーション実行リクエストの承認・拒否操作を提供する共通バナーコンポーネント。
 */

import { Check, ShieldAlert, XCircle } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { formatDate } from '@/lib/utils'
import type { AutomationConfirmationItem } from '@/types'

/**
 * EN: Props accepted by AutomationConfirmationsBanner component.
 * JA: AutomationConfirmationsBanner コンポーネントのプロパティ定義。
 */
export interface AutomationConfirmationsBannerProps {
  confirmations: AutomationConfirmationItem[]
  actingConfId: string | null
  locale: string
  canExecute?: boolean
  showServerName?: boolean
  onDecision: (confId: string, approve: boolean) => void
}

/**
 * EN: Renders pending automation confirmation items with execution approval actions.
 * JA: 承認待ち状態のオートメーション実行確認一覧と承認・拒否ボタンを描画します。
 */
export default function AutomationConfirmationsBanner({
  confirmations,
  actingConfId,
  locale,
  canExecute = true,
  showServerName = false,
  onDecision,
}: AutomationConfirmationsBannerProps) {
  const { t } = useI18n()
  const { timezone } = useAppSettings()
  if (confirmations.length === 0) return null

  return (
    <div className="card-puffy border-amber-300/60 bg-amber-50/70 p-4 dark:border-amber-700/40 dark:bg-amber-950/20">
      <div className="mb-3 flex items-center gap-2 text-sm font-black text-amber-800 dark:text-amber-200">
        <ShieldAlert size={18} />
        <span>{t('automation.confirmations_pending_title')} ({confirmations.length})</span>
      </div>
      <div className="space-y-2">
        {confirmations.map((conf) => (
          <div key={conf.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white/80 px-4 py-3 text-xs dark:bg-dream-surface/80">
            <div>
              <p className="font-bold text-gray-800 dark:text-white">
                {conf.profile_name || conf.profile_id}
                {showServerName && conf.server_name ? ` (${conf.server_name})` : ''}
              </p>
              <p className="text-gray-500 dark:text-gray-400">
                {t('automation.confirmation_expires')}: {formatDate(conf.expires_at, timezone, locale)}
              </p>
            </div>
            {canExecute && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={actingConfId === conf.id}
                  onClick={() => onDecision(conf.id, true)}
                  className="btn-puffy-green flex items-center gap-1 rounded-2xl px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-50"
                >
                  <Check size={14} /> {t('automation.confirmation_approve')}
                </button>
                <button
                  type="button"
                  disabled={actingConfId === conf.id}
                  onClick={() => onDecision(conf.id, false)}
                  className="btn-puffy-pink flex items-center gap-1 rounded-2xl px-3 py-1.5 text-xs font-bold text-gray-800 disabled:opacity-50"
                >
                  <XCircle size={14} /> {t('automation.confirmation_reject')}
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
