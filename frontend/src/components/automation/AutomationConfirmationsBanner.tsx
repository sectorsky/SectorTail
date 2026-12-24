'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared banner listing pending automation execution confirmations with approve and reject controls.
 * JA: 承認待ちオートメーション実行リクエストの承認・拒否操作を提供する共通バナーコンポーネント。
 */

import { Check, ShieldAlert } from 'lucide-react'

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
    <section aria-label={t('automation.confirmations_pending_title')} className="space-y-3 rounded-3xl border-2 border-amber-300 bg-amber-50 p-5 dark:border-amber-500/40 dark:bg-amber-500/10">
      <h2 className="flex items-center gap-2.5 text-lg font-extrabold text-amber-900 dark:text-amber-100"><ShieldAlert size={21} aria-hidden="true" /> {t('automation.confirmations_pending_title')}</h2>
      <ul className="space-y-2.5">
        {confirmations.map((conf) => (
          <li key={conf.id} className="flex flex-wrap items-center gap-3 rounded-2xl bg-white/85 px-4 py-3 dark:bg-dream-surface">
            <div className="min-w-0 flex-1 basis-48">
              <p className="break-words text-base font-extrabold text-gray-800 dark:text-white">
                {conf.profile_name || conf.profile_id}
                {showServerName && conf.server_name ? ` (${conf.server_name})` : ''}
              </p>
              <p className="text-sm text-gray-600 dark:text-gray-300">{t('automation.confirmation_expires')}: {formatDate(conf.expires_at, timezone, locale)}</p>
            </div>
            {canExecute && (
              <div className="flex gap-2.5">
                <button type="button" disabled={actingConfId === conf.id} onClick={() => onDecision(conf.id, false)} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-50">{t('automation.confirmation_reject')}</button>
                <button type="button" disabled={actingConfId === conf.id} onClick={() => onDecision(conf.id, true)} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50"><Check size={17} aria-hidden="true" /> {t('automation.confirmation_approve')}</button>
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
