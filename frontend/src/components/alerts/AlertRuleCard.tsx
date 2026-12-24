'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One notification rule, written as a sentence, with a switch and an edit button.
 * JA: 通知ルール 1 件。内容を 1 文で示し、オン・オフと編集のボタンを置く。
 */
import { useEffect, useState } from 'react'
import { BellOff, BellRing, FlaskConical, Pencil, Trash2 } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { describeAlertRule, type AlertRuleItem } from '@/lib/alertRules'
import { cn, formatDate, langToBcp47 } from '@/lib/utils'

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

export const SEVERITY_TONES: Record<string, string> = {
  info: 'bg-pastel-blue/35 text-blue-800 dark:bg-blue-900/40 dark:text-dream-neon-blue',
  warning: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-dream-neon-yellow',
  critical: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
}

const SILENCE_HOURS = [1, 6, 24]

export default function AlertRuleCard({ rule, servers, canWrite, onDryRun, onSilence, onToggle, onEdit, onDelete }: AlertRuleCardProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const [nowMs, setNowMs] = useState(0)
  useEffect(() => {
    // EN: Reading the clock in an effect keeps the first render identical on server and browser.
    // JA: 時計の読み取りは描画後に行い、サーバーとブラウザの最初の描画をそろえる。
    const first = window.setTimeout(() => setNowMs(Date.now()), 0)
    const timer = rule.silenced_until ? window.setInterval(() => setNowMs(Date.now()), 30_000) : undefined
    return () => {
      window.clearTimeout(first)
      window.clearInterval(timer)
    }
  }, [rule.silenced_until])

  const silenced = Boolean(rule.silenced_until && nowMs > 0 && new Date(rule.silenced_until).getTime() > nowMs)
  const server = rule.server_id ? servers.find((item) => item.id === rule.server_id) : null
  const target = rule.server_id ? server?.display_name || server?.name || rule.server_id : t('alerts.server_all')
  const name = rule.name || t(`alerts.metric_${rule.metric}`)
  const channels = (rule.channels || []).map((channel) => t(`alerts.channel_${channel}`)).join(t('ui.list_separator'))

  return (
    <article aria-label={name} className={cn('card-puffy flex flex-col gap-3 p-5', !rule.is_enabled && 'opacity-75')}>
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="flex flex-wrap items-center gap-2 text-lg font-extrabold leading-snug text-gray-800 dark:text-white">
            <span className="min-w-0 break-words">{name}</span>
            <span className={cn('rounded-full px-2.5 py-0.5 text-xs font-bold', SEVERITY_TONES[rule.severity] ?? SEVERITY_TONES.warning)}>{t(`alerts.severity_${rule.severity}`)}</span>
          </h3>
          <p className="mt-1 text-base text-gray-700 dark:text-gray-200">{describeAlertRule(t, rule)}</p>
        </div>
        {canWrite && (
          <div className="shrink-0">
            <Switch checked={rule.is_enabled} onChange={onToggle} label={<span className="sr-only">{`${name}: ${rule.is_enabled ? t('alerts.disable') : t('alerts.enable')}`}</span>} />
          </div>
        )}
      </div>
      {silenced && rule.silenced_until && (
        <p className="flex flex-wrap items-center gap-2 rounded-2xl bg-amber-50 px-3.5 py-2 text-sm font-bold text-amber-900 dark:bg-amber-900/20 dark:text-dream-neon-yellow">
          <BellOff size={16} aria-hidden="true" className="shrink-0" />
          {t('alerts.silenced_until_badge', { time: formatDate(rule.silenced_until, timezone, langToBcp47(lang)) })}
        </p>
      )}
      <footer className="flex flex-wrap items-center gap-2.5">
        <p className="min-w-0 flex-1 basis-full text-sm text-gray-600 dark:text-gray-300 sm:basis-40">
          {target}{channels && ` ・ ${t('alerts.sent_to', { channels })}`}
        </p>
        {canWrite && (
          <button type="button" onClick={onEdit} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
            <Pencil size={16} aria-hidden="true" /> {t('common.edit')}
          </button>
        )}
        <ActionMenu
          items={[
            { key: 'test', label: t('alerts.dry_run_btn'), icon: FlaskConical, onSelect: onDryRun },
            ...SILENCE_HOURS.map((hours) => ({
              key: `silence-${hours}`,
              label: t('alerts.silence_hours_title', { hours }),
              icon: BellOff,
              onSelect: () => onSilence(hours * 60),
              hidden: !canWrite || silenced,
            })),
            { key: 'unsilence', label: t('alerts.unsilence_btn'), icon: BellRing, onSelect: () => onSilence(null), hidden: !canWrite || !silenced },
            { key: 'delete', label: t('alerts.delete_rule'), icon: Trash2, onSelect: onDelete, danger: true, hidden: !canWrite },
          ]}
        />
      </footer>
    </article>
  )
}
