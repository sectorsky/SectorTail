'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Notice, warning, and risk-acknowledgement banners rendered inside the server version upgrade modal.
 * JA: サーバーバージョン更新モーダル内の各種案内・警告・リスク確認バナーを描画するコンポーネント。
 */

import { AlertTriangle, CheckCircle2, Info, ShieldCheck } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface ServerUpgradeNoticesProps {
  isAlreadyUpToDate: boolean
  effectiveTargetVersion: string
  isDowngrade: boolean
  javaPinIncompatible: boolean
  javaMissingRecommended: boolean
  recJava: number | null
  pinnedMajor: number | null
  isCoreSwitch: boolean
  currentServerType: string
  effectiveServerType: string
  isSwitchingToFolia: boolean
  needsRiskAck: boolean
  acknowledgedRisk: boolean
  onChangeAcknowledgedRisk: (checked: boolean) => void
}

/**
 * EN: Render state-dependent safety, compatibility, and already-up-to-date notices for server upgrades.
 * JA: サーバー更新の状態に応じた安全性・互換性・最新版導入済みの案内バナーを表示する。
 */
export default function ServerUpgradeNotices({
  isAlreadyUpToDate,
  effectiveTargetVersion,
  isDowngrade,
  javaPinIncompatible,
  javaMissingRecommended,
  recJava,
  pinnedMajor,
  isCoreSwitch,
  currentServerType,
  effectiveServerType,
  isSwitchingToFolia,
  needsRiskAck,
  acknowledgedRisk,
  onChangeAcknowledgedRisk,
}: ServerUpgradeNoticesProps) {
  const { t } = useI18n()

  return (
    <>
      {isAlreadyUpToDate && (
        <div className="flex items-start gap-2 p-3 rounded-2xl border border-emerald-300/60 bg-emerald-50 dark:border-emerald-700/50 dark:bg-emerald-900/25 text-xs font-semibold text-emerald-700 dark:text-emerald-300 shadow-sm">
          <CheckCircle2 size={16} className="shrink-0 mt-0.5" />
          <span>{t('server_upgrade.already_latest_notice', { version: effectiveTargetVersion })}</span>
        </div>
      )}

      {isDowngrade && (
        <div className="flex items-start gap-2 p-3 rounded-2xl border-2 border-red-300/70 bg-red-50 dark:border-red-700/50 dark:bg-red-900/25 text-xs font-semibold text-red-700 dark:text-red-300 shadow-sm">
          <AlertTriangle size={16} className="shrink-0 mt-0.5" />
          <span>{t('server_upgrade.downgrade_warning')}</span>
        </div>
      )}

      {(javaPinIncompatible || javaMissingRecommended) && recJava !== null && (
        <div className="flex items-start gap-2 p-3 rounded-2xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/50 dark:bg-amber-900/25 text-xs font-semibold text-amber-700 dark:text-amber-300 shadow-sm">
          <AlertTriangle size={16} className="shrink-0 mt-0.5" />
          <span>
            {javaPinIncompatible
              ? t('server_upgrade.java_pin_incompatible_warning', { pinned: pinnedMajor ?? '', recommended: recJava })
              : t('server_upgrade.java_missing_warning', { recommended: recJava })}
          </span>
        </div>
      )}

      {isCoreSwitch && (
        <div className="flex items-start gap-2 p-3 rounded-2xl border border-pastel-blue/40 bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg/60 text-xs text-gray-700 dark:text-gray-200 shadow-sm">
          <Info size={16} className="text-pastel-blue shrink-0 mt-0.5" />
          <span>
            {t('server_upgrade.core_switch_notice', {
              from: currentServerType.toUpperCase(),
              to: effectiveServerType.toUpperCase(),
            })}
          </span>
        </div>
      )}

      {isSwitchingToFolia && (
        <div className="flex items-start gap-2 p-3 rounded-2xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/50 dark:bg-amber-900/25 text-xs font-semibold text-amber-700 dark:text-amber-300 shadow-sm">
          <AlertTriangle size={16} className="shrink-0 mt-0.5" />
          <span>{t('server_upgrade.folia_plugin_warning')}</span>
        </div>
      )}

      {needsRiskAck && (
        <label className="flex items-start gap-2.5 p-3 rounded-2xl border border-red-200/70 dark:border-red-700/40 bg-red-50/60 dark:bg-red-900/15 cursor-pointer text-xs font-bold text-gray-700 dark:text-gray-200 shadow-sm">
          <input
            type="checkbox"
            checked={acknowledgedRisk}
            onChange={(e) => onChangeAcknowledgedRisk(e.target.checked)}
            className="w-4 h-4 mt-0.5 rounded cursor-pointer shrink-0"
          />
          <span>{t('server_upgrade.risk_ack_checkbox')}</span>
        </label>
      )}

      <div className="flex items-start gap-2 p-3 rounded-xl bg-pastel-blue/10 dark:bg-dream-surface/40 border border-pastel-blue/20 dark:border-dream-border/50 text-[11px] text-gray-600 dark:text-gray-300 leading-relaxed shadow-sm">
        <ShieldCheck size={16} className="text-pastel-blue shrink-0 mt-0.5" />
        <span>{t('server_upgrade.backup_notice')}</span>
      </div>
    </>
  )
}
