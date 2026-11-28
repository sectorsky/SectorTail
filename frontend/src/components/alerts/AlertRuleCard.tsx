'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Alert rule summary row card with active silence indicator, quick silence presets, dry-run, and edit actions.
 * JA: サイレンス状態バッジ、クイックサイレンス操作、ドライラン実行、および編集ボタンを備えたアラートルールカード。
 */

import { useEffect, useState } from 'react'
import { BellOff, BellRing, FlaskConical, Pencil, Power, Trash2 } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import type { AlertRuleFormData } from '@/components/alerts/AlertRuleModal'
import { formatDate, langToBcp47 } from '@/lib/utils'

export interface AlertRuleItem extends AlertRuleFormData {
  id: string
  silenced_until?: string | null
}

interface AlertRuleCardProps {
  rule: AlertRuleItem
  servers: { id: string; name: string; display_name?: string }[]
  canWrite: boolean
  onDryRun: () => void
  onSilence: (minutes: number | null) => void
  onToggle: () => void
  onEdit: () => void
  onDelete: () => void
}

const SEV_COLOR: Record<string, string> = {
  info: 'bg-pastel-blue/35 text-blue-700 dark:bg-blue-500/20 dark:text-blue-200',
  warning: 'bg-pastel-yellow/55 text-amber-800 dark:bg-amber-500/20 dark:text-amber-200',
  critical: 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-200',
}

/**
 * EN: Render individual alert rule row with silence status controls and dry-run diagnostic launch.
 * JA: サイレンス制御および無副作用ドライラン起動ボタンを備えた個別アラートルール行を描画する。
 */
export default function AlertRuleCard({
  rule,
  servers,
  canWrite,
  onDryRun,
  onSilence,
  onToggle,
  onEdit,
  onDelete,
}: AlertRuleCardProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const [nowMs, setNowMs] = useState<number>(0)
  useEffect(() => {
    // EN: Defer timestamp sync to browser effect to keep render pure and track active silence expirations.
    // JA: レンダー純粋性およびハイドレーション整合性を保つため、現在時刻同期をクライアントエフェクト内で遅延実行する。
    const syncTimer = window.setTimeout(() => setNowMs(Date.now()), 0)
    if (!rule.silenced_until) {
      return () => window.clearTimeout(syncTimer)
    }
    const intervalId = window.setInterval(() => setNowMs(Date.now()), 30_000)
    return () => {
      window.clearTimeout(syncTimer)
      window.clearInterval(intervalId)
    }
  }, [rule.silenced_until])
  const isSilenced = Boolean(rule.silenced_until && nowMs > 0 && new Date(rule.silenced_until).getTime() > nowMs)
  const srv = rule.server_id ? servers.find((s) => s.id === rule.server_id) : null
  const serverLabel = rule.server_id ? (srv?.display_name || srv?.name || rule.server_id) : t('alerts.server_all')

  return (
    <div className={`card-puffy flex flex-wrap items-center gap-3 p-4 ${rule.is_enabled ? '' : 'opacity-60'}`}>
      <span className={`rounded-full px-2 py-0.5 text-[11px] font-black ${SEV_COLOR[rule.severity] || SEV_COLOR.warning}`}>
        {t(`alerts.severity_${rule.severity}`)}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="truncate font-black text-gray-800 dark:text-white">
            {rule.name || t(`alerts.metric_${rule.metric}`)}
          </p>
          {isSilenced && rule.silenced_until && (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-black text-amber-700 dark:bg-amber-500/20 dark:text-amber-300">
              <BellOff size={11} />
              {t('alerts.silenced_until_badge', { time: formatDate(rule.silenced_until, timezone, locale) })}
            </span>
          )}
        </div>
        <p className="text-xs font-semibold text-gray-400">
          {t(`alerts.metric_${rule.metric}`)} {t(`alerts.op_${rule.operator}`)} {rule.threshold}{rule.unit}
          {rule.recover_threshold != null && ` / ${t('alerts.recover_short')} ${rule.recover_threshold}${rule.unit}`}
          {rule.duration_seconds > 0 && ` / ${t('alerts.duration_short', { seconds: rule.duration_seconds })}`}
          {' / '}{serverLabel}
        </p>
      </div>
      <div className="flex flex-wrap gap-1">
        {(rule.channels || []).map((ch) => (
          <span key={ch} className="rounded-full bg-gray-100 px-2 py-0.5 text-[10px] font-bold text-gray-500 dark:bg-dream-border dark:text-gray-300">
            {t(`alerts.channel_${ch}`)}
          </span>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-1">
        <button
          type="button"
          onClick={onDryRun}
          title={t('alerts.dry_run_btn')}
          aria-label={t('alerts.dry_run_btn')}
          className="rounded-xl p-2 text-violet-500 hover:bg-violet-50 dark:text-violet-300 dark:hover:bg-violet-500/10"
        >
          <FlaskConical size={16} />
        </button>
        {canWrite && (
          <>
            {isSilenced ? (
              <button
                type="button"
                onClick={() => onSilence(null)}
                title={t('alerts.unsilence_btn')}
                className="inline-flex items-center gap-1 rounded-xl bg-amber-100/80 px-2 py-1 text-[11px] font-bold text-amber-700 hover:bg-amber-200 dark:bg-amber-500/20 dark:text-amber-200"
              >
                <BellRing size={12} /> {t('alerts.unsilence_btn')}
              </button>
            ) : (
              <div className="flex items-center gap-0.5">
                {[60, 360, 1440].map((mins) => (
                  <button
                    key={mins}
                    type="button"
                    onClick={() => onSilence(mins)}
                    title={t('alerts.silence_hours_title', { hours: mins / 60 })}
                    className="rounded-xl px-1.5 py-1 text-[10px] font-bold text-gray-500 hover:bg-amber-50 hover:text-amber-600 dark:text-gray-300 dark:hover:bg-amber-500/10"
                  >
                    {mins / 60}h
                  </button>
                ))}
              </div>
            )}
            <button
              type="button"
              onClick={onToggle}
              aria-pressed={rule.is_enabled}
              title={rule.is_enabled ? t('alerts.disable') : t('alerts.enable')}
              className="rounded-xl p-2 hover:bg-gray-100 dark:hover:bg-dream-border"
            >
              <Power size={16} className={rule.is_enabled ? 'text-green-500' : 'text-gray-400'} />
            </button>
            <button
              type="button"
              onClick={onEdit}
              title={t('alerts.edit_rule')}
              className="rounded-xl p-2 hover:bg-gray-100 dark:hover:bg-dream-border"
            >
              <Pencil size={16} className="text-gray-500 dark:text-gray-300" />
            </button>
            <button
              type="button"
              onClick={onDelete}
              title={t('alerts.delete_rule')}
              className="rounded-xl p-2 hover:bg-red-50 dark:hover:bg-red-900/30"
            >
              <Trash2 size={16} className="text-red-400" />
            </button>
          </>
        )}
      </div>
    </div>
  )
}
