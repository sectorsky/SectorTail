'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Advanced tab for Admin Settings covering loopback JMX telemetry, retention cleanup, and read-only env summary.
 * JA: 管理者設定の「詳細」タブ（ループバック JMX 設定・保持データ削除・環境変数サマリー）。
 */

import { useMemo, useState } from 'react'
import { ChevronDown, ChevronRight, Copy, HelpCircle } from 'lucide-react'
import toast from 'react-hot-toast'

import { YumekawaIcon } from '@/components/icons/YumekawaIcon'
import { useI18n } from '@/contexts/I18nContext'
import type { AdminSettingsValues, EnvEntry } from '@/hooks/useAdminSettings'
import PrivacyRetentionCard from './PrivacyRetentionCard'

const JMX_JVM_SNIPPET = '-javaagent:/path/to/jmx_prometheus_javaagent.jar=127.0.0.1:9404:/path/to/config.yaml'

interface Props {
  canWriteSettings: boolean
  settings: AdminSettingsValues
  onChangeField: (key: keyof AdminSettingsValues, val: string) => void
  envList: EnvEntry[]
}

export default function AdminAdvancedSettingsTab({
  canWriteSettings,
  settings,
  onChangeField,
  envList,
}: Props) {
  const { t } = useI18n()
  const [showJmxGuide, setShowJmxGuide] = useState(false)

  const copyJmxSnippet = async () => {
    try {
      await navigator.clipboard.writeText(JMX_JVM_SNIPPET)
      toast.success(t('settings.jmx_guide_copied'))
    } catch {
      toast.error(t('common.error'))
    }
  }

  const envRows = useMemo(
    () =>
      envList.map((row) => ({
        key: row.key,
        label: t(`settings.env_keys.${row.key}`) || row.key,
        value: row.is_set ? row.value : t('settings.env_not_set'),
      })),
    [envList, t],
  )

  const jmxEnabled = settings.metrics_jmx_enabled === 'true'

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
        <div className="card-puffy min-w-0 space-y-4 p-6">
          <h2 className="flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
            <YumekawaIcon name="chart" tone="pink" size={20} />
            <span>{t('settings.jmx_section_title')}</span>
          </h2>
          <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.jmx_section_desc')}</p>
          <label className="flex cursor-pointer items-center justify-between gap-3 rounded-2xl border border-pastel-blue/20 bg-pastel-blue/10 px-4 py-3 dark:border-dream-border dark:bg-dream-bg/60">
            <div>
              <p className="text-sm font-bold text-gray-700 dark:text-white">{t('settings.jmx_enabled_label')}</p>
              <p className="text-xs text-gray-500 dark:text-gray-400">{t('settings.jmx_enabled_hint')}</p>
            </div>
            <input
              type="checkbox"
              disabled={!canWriteSettings}
              checked={jmxEnabled}
              onChange={(e) => onChangeField('metrics_jmx_enabled', e.target.checked ? 'true' : 'false')}
              className="h-4 w-4 rounded accent-pastel-blue disabled:opacity-50"
            />
          </label>
          <div>
            <label className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-400">
              {t('settings.jmx_url_label')}
            </label>
            <input
              type="text"
              disabled={!canWriteSettings}
              value={settings.metrics_jmx_url}
              onChange={(e) => onChangeField('metrics_jmx_url', e.target.value)}
              placeholder="http://127.0.0.1:9404/metrics"
              className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 font-mono text-sm text-gray-800 focus:border-pastel-blue focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-white"
            />
            <p className="mt-1.5 text-[11px] font-semibold text-gray-400 dark:text-gray-400">
              {t('settings.jmx_loopback_hint')}
            </p>
          </div>
          <div className="overflow-hidden rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 dark:border-dream-border dark:bg-dream-bg/50">
            <button
              type="button"
              onClick={() => setShowJmxGuide((v) => !v)}
              className="flex w-full items-center justify-between px-3.5 py-2 text-xs font-bold text-gray-700 hover:bg-pastel-blue/10 dark:text-gray-200"
            >
              <span className="flex items-center gap-1.5">
                <HelpCircle size={13} className="text-pastel-blue dark:text-dream-neon-blue" />
                <span>{t('settings.jmx_guide_toggle')}</span>
              </span>
              {showJmxGuide ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
            </button>
            {showJmxGuide && (
              <div className="space-y-2 border-t border-pastel-blue/20 p-3 text-xs text-gray-600 dark:border-dream-border dark:text-gray-300">
                <p>{t('settings.jmx_guide_desc')}</p>
                <div className="flex items-center gap-2 rounded-xl bg-gray-950 p-2.5 font-mono text-[11px] text-green-400">
                  <code className="flex-1 break-all">{JMX_JVM_SNIPPET}</code>
                  <button
                    type="button"
                    onClick={() => void copyJmxSnippet()}
                    aria-label={t('common.copy')}
                    className="shrink-0 rounded-lg border border-gray-700 p-1.5 text-gray-300 hover:bg-gray-800"
                  >
                    <Copy size={12} />
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        <PrivacyRetentionCard canWriteSettings={canWriteSettings} />
      </div>

      <div className="card-puffy p-6">
        <h2 className="mb-4 flex items-center gap-2 text-xl font-black text-gray-800 dark:text-white">
          <YumekawaIcon name="gear" tone="blue" size={20} />
          <span>{t('settings.env_section')}</span>
        </h2>
        <p className="text-sm text-gray-500 dark:text-gray-400">
          {t('settings.env_desc').split('.env').map((part: string, i: number, arr: string[]) =>
            i < arr.length - 1 ? (
              <span key={i}>
                {part}
                <code className="rounded bg-gray-100 px-2 py-0.5 dark:bg-dream-bg dark:text-gray-200">.env</code>
              </span>
            ) : (
              <span key={i}>{part}</span>
            ),
          )}
        </p>
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          {envRows.length === 0 && <p className="text-sm text-gray-400 dark:text-gray-500">{t('settings.env_unavailable')}</p>}
          {envRows.map(({ key, label, value }) => (
            <div key={key} className="flex min-w-0 items-center justify-between gap-3 rounded-xl border border-pastel-blue/20 bg-pastel-blue/10 p-3 dark:border-dream-border dark:bg-dream-bg/60">
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-bold text-gray-700 dark:text-white" title={label}>{label}</p>
                <p className="truncate font-mono text-xs text-gray-400 dark:text-gray-400">{key}</p>
              </div>
              <span className="min-w-0 max-w-[50%] truncate text-right font-mono text-sm font-bold text-gray-500 dark:text-gray-300" title={String(value)}>{value}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
