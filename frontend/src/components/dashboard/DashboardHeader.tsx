'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Top of the home screen: the overall state in one sentence, and the controls for rearranging the page.
 * JA: ホームの先頭部分。全体の状態を 1 文で伝え、表示の配置を変える操作を置く。
 */
import { Check, RefreshCw, RotateCcw, SlidersHorizontal, X } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useI18n } from '@/contexts/I18nContext'
import { DASHBOARD_REFRESH_INTERVALS, type DashboardRefreshInterval } from '@/hooks/useDashboard'
import { formatEpochInTz } from '@/lib/datetimeTz'
import { cn, langToBcp47 } from '@/lib/utils'
import type { DashboardLiveServerItem, DashboardPresetId } from '@/types'

interface DashboardHeaderProps {
  servers?: DashboardLiveServerItem[]
  lastUpdatedAt: number | null
  refreshing: boolean
  refreshIntervalSec: DashboardRefreshInterval
  isEditing: boolean
  savingLayout: boolean
  presets: DashboardPresetId[]
  onRefresh: () => void
  onChangeRefreshInterval: (sec: DashboardRefreshInterval) => void
  onStartEditing: () => void
  onCancelEditing: () => void
  onSaveLayout: () => void
  onApplyPreset: (preset: DashboardPresetId) => void
}

const BUTTON = 'inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-50'

export default function DashboardHeader({
  servers,
  lastUpdatedAt,
  refreshing,
  refreshIntervalSec,
  isEditing,
  savingLayout,
  presets,
  onRefresh,
  onChangeRefreshInterval,
  onStartEditing,
  onCancelEditing,
  onSaveLayout,
  onApplyPreset,
}: DashboardHeaderProps) {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const time = lastUpdatedAt ? formatEpochInTz(lastUpdatedAt, timezone, langToBcp47(lang), false) : '—'
  const running = (servers ?? []).filter((server) => server.status === 'running')
  const players = running.reduce((sum, server) => sum + (server.player_count ?? 0), 0)
  const summary = !servers?.length
    ? ''
    : running.length === 0
      ? t('home.summary_none')
      : t(players > 0 ? 'home.summary_players' : 'home.summary_empty', { running: running.length, total: servers.length, players })

  if (isEditing) {
    return (
      <section aria-label={t('dashboard.edit_mode')} className="card-puffy space-y-4 p-5">
        <div className="flex flex-wrap items-center gap-3">
          <p className="min-w-0 flex-1 basis-60 text-sm font-semibold text-gray-700 dark:text-gray-200">{t('dashboard.edit_hint')}</p>
          <button type="button" onClick={onCancelEditing} disabled={savingLayout} className={`btn-plain ${BUTTON}`}>
            <X size={16} aria-hidden="true" /> {t('dashboard.edit_cancel')}
          </button>
          <button type="button" onClick={onSaveLayout} disabled={savingLayout} className={`btn-puffy btn-puffy-green ${BUTTON}`}>
            <Check size={16} aria-hidden="true" /> {savingLayout ? t('dashboard.edit_saving') : t('dashboard.edit_save')}
          </button>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-bold text-gray-600 dark:text-gray-300">{t('dashboard.presets_label')}</span>
          {presets.map((preset) => (
            <button key={preset} type="button" onClick={() => onApplyPreset(preset)} disabled={savingLayout} className={`btn-plain ${BUTTON}`}>
              {t(`dashboard.preset_${preset}`)}
            </button>
          ))}
          <button type="button" onClick={() => onApplyPreset('home')} disabled={savingLayout} className={`btn-plain ${BUTTON}`}>
            <RotateCcw size={16} aria-hidden="true" /> {t('dashboard.edit_reset')}
          </button>
        </div>
        <label className="flex flex-wrap items-center gap-2.5 text-sm font-bold text-gray-600 dark:text-gray-300">
          {t('dashboard.refresh_interval_label')}
          <select
            value={refreshIntervalSec}
            onChange={(event) => onChangeRefreshInterval(Number(event.target.value) as DashboardRefreshInterval)}
            className="min-h-11 rounded-2xl border-2 border-pastel-blue/50 bg-white px-3 text-sm font-bold text-gray-800 dark:border-dream-border dark:bg-dream-surface dark:text-white"
          >
            {DASHBOARD_REFRESH_INTERVALS.map((seconds) => (
              <option key={seconds} value={seconds}>{seconds === 0 ? t('dashboard.refresh_off') : t('dashboard.refresh_seconds', { sec: seconds })}</option>
            ))}
          </select>
        </label>
      </section>
    )
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <div className="min-w-0 flex-1 basis-60">
        {summary && <p className="text-lg font-extrabold leading-snug text-gray-800 dark:text-white sm:text-xl">{summary}</p>}
        <p className="text-sm text-gray-500 dark:text-gray-300">{t('dashboard.last_updated', { time })}</p>
      </div>
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={onRefresh}
          disabled={refreshing}
          aria-label={t('dashboard.refresh')}
          title={t('dashboard.refresh')}
          className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center px-3"
        >
          <RefreshCw size={18} aria-hidden="true" className={cn(refreshing && 'animate-spin')} />
        </button>
        <ActionMenu items={[{ key: 'edit', label: t('dashboard.edit_mode'), icon: SlidersHorizontal, onSelect: onStartEditing }]} />
      </div>
    </div>
  )
}
