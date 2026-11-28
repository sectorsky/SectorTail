'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Configuration panel for the standalone Scheduler Dry-Run Simulator with explanatory tips and mock trigger overrides.
 * JA: 解説 Tips と仮想トリガー・環境オーバーライド入力を備えた独立スケジューラー・ドライラン・シミュレーター操作パネル。
 */

import { FlaskConical, Play, RotateCcw, ShieldCheck } from 'lucide-react'
import { motion } from 'framer-motion'

import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { MockServerStatus } from '@/hooks/useSchedulerDryRun'
import { DRY_RUN_SCENARIO_PRESETS, buildPresetLocalDatetime } from './dryRunFormatters'
import { buildSchedulerTriggerSummary } from '@/lib/schedulerUi'

const MOCK_EVENT_OPTIONS = [
  'host.host_started',
  'server_state.start_complete',
  'server_state.stop_complete',
  'server_state.crashed',
  'server_state.start_failed',
  'backup.completed',
  'backup.failed',
  'player.join_from_empty',
  'player.last_left',
  'update.server_update_detected',
  'manual.system_started',
] as const

const MOCK_STATUS_OPTIONS: MockServerStatus[] = [
  '',
  'running',
  'stopped',
  'starting',
  'stopping',
  'crashed',
  'error',
]

const INPUT_CLS = 'w-full rounded-2xl border border-pastel-blue/40 bg-white/90 px-3 py-2 text-xs font-semibold text-gray-800 outline-none focus:border-pastel-purple dark:border-dream-border dark:bg-dream-bg dark:text-white'

/**
 * EN: Props accepted by SchedulerDryRunSimulator component.
 * JA: SchedulerDryRunSimulator コンポーネントのプロパティ定義。
 */
export interface SchedulerDryRunSimulatorProps {
  profiles: any[]
  selectedProfileId: string
  onSelectProfileId: (id: string) => void
  selectedProfile: any | null
  bypassConditions: boolean
  onChangeBypassConditions: (val: boolean) => void
  mockServerStatus: MockServerStatus
  onChangeMockServerStatus: (val: MockServerStatus) => void
  mockPlayerCount: string
  onChangeMockPlayerCount: (val: string) => void
  mockTps: string
  onChangeMockTps: (val: string) => void
  mockMaintenanceMode: '' | 'true' | 'false'
  onChangeMockMaintenanceMode: (val: '' | 'true' | 'false') => void
  simulatedNow: string
  onChangeSimulatedNow: (val: string) => void
  mockEvents: string[]
  onToggleMockEvent: (ev: string) => void
  onReset: () => void
  onRun: () => void
  running: boolean
}

/**
 * EN: Renders the sandbox simulator controls, tips banner, and mock runtime override inputs.
 * JA: サンドボックス検証の解説バナー、評価モード切替、および仮想ランタイム入力 UI を描画します。
 */
export default function SchedulerDryRunSimulator({
  profiles,
  selectedProfileId,
  onSelectProfileId,
  selectedProfile,
  bypassConditions,
  onChangeBypassConditions,
  mockServerStatus,
  onChangeMockServerStatus,
  mockPlayerCount,
  onChangeMockPlayerCount,
  mockTps,
  onChangeMockTps,
  mockMaintenanceMode,
  onChangeMockMaintenanceMode,
  simulatedNow,
  onChangeSimulatedNow,
  mockEvents,
  onToggleMockEvent,
  onReset,
  onRun,
  running,
}: SchedulerDryRunSimulatorProps) {
  const { t } = useI18n()

  return (
    <div className="space-y-4">
      <div className="card-puffy border-emerald-300/60 bg-emerald-50/70 p-4 dark:border-emerald-700/40 dark:bg-emerald-950/20">
        <div className="flex items-start gap-3">
          <ShieldCheck size={20} className="mt-0.5 shrink-0 text-emerald-600 dark:text-emerald-300" />
          <div className="space-y-1 text-xs leading-relaxed text-emerald-900 dark:text-emerald-100">
            <p className="font-black">{t('scheduler.test_console.tip_banner_title')}</p>
            <p>{t('scheduler.test_console.tip_banner_body')}</p>
          </div>
        </div>
      </div>

      <div className="card-puffy space-y-5 p-5">
        <div className="space-y-2">
          <div className="flex items-center gap-1.5">
            <label className="text-xs font-black text-gray-700 dark:text-gray-200">{t('scheduler.test_console.profile_select_label')}</label>
            <Tooltip text={t('scheduler.test_console.profile_select_tip')} ariaLabel={t('scheduler.test_console.profile_select_label')} />
          </div>
          <select
            value={selectedProfileId}
            onChange={(e) => onSelectProfileId(e.target.value)}
            className={INPUT_CLS}
          >
            {profiles.length === 0 && <option value="">{t('scheduler.no_profiles')}</option>}
            {profiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.is_enabled ? t('scheduler.test_console.profile_enabled') : t('scheduler.test_console.profile_disabled')})
              </option>
            ))}
          </select>
          {selectedProfile && (
            <p className="rounded-2xl bg-pastel-blue/20 px-3 py-2 font-mono text-[11px] text-gray-600 dark:bg-dream-bg dark:text-gray-300">
              {buildSchedulerTriggerSummary(t, selectedProfile.trigger_type, selectedProfile.trigger_config)}
            </p>
          )}
        </div>

        <div className="space-y-2">
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-black text-gray-700 dark:text-gray-200">{t('scheduler.test_console.eval_mode_label')}</span>
            <Tooltip text={t('scheduler.test_console.eval_mode_tip')} ariaLabel={t('scheduler.test_console.eval_mode_label')} />
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => onChangeBypassConditions(false)}
              className={`rounded-2xl border px-3 py-2.5 text-left text-xs transition ${
                !bypassConditions
                  ? 'border-pastel-purple bg-pastel-purple/20 font-bold text-gray-900 shadow-sm dark:border-pastel-purple/70 dark:bg-pastel-purple/20 dark:text-white'
                  : 'border-pastel-blue/30 bg-white/70 text-gray-600 dark:border-dream-border dark:bg-dream-surface/60 dark:text-gray-300'
              }`}
            >
              <p className="font-bold">{t('scheduler.test_console.eval_mode_standard')}</p>
              <p className="mt-0.5 text-[11px] opacity-80">{t('scheduler.test_console.eval_mode_standard_desc')}</p>
            </button>
            <button
              type="button"
              onClick={() => onChangeBypassConditions(true)}
              className={`rounded-2xl border px-3 py-2.5 text-left text-xs transition ${
                bypassConditions
                  ? 'border-amber-400 bg-amber-100/70 font-bold text-amber-950 shadow-sm dark:border-amber-500/70 dark:bg-amber-950/40 dark:text-amber-100'
                  : 'border-pastel-blue/30 bg-white/70 text-gray-600 dark:border-dream-border dark:bg-dream-surface/60 dark:text-gray-300'
              }`}
            >
              <p className="font-bold">{t('scheduler.test_console.eval_mode_bypass')}</p>
              <p className="mt-0.5 text-[11px] opacity-80">{t('scheduler.test_console.eval_mode_bypass_desc')}</p>
            </button>
          </div>
        </div>

        <div className="space-y-3 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-4 dark:border-dream-border dark:bg-dream-surface/50">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <span className="text-xs font-black text-gray-800 dark:text-white">{t('scheduler.test_console.overrides_title')}</span>
              <Tooltip text={t('scheduler.test_console.overrides_tip')} ariaLabel={t('scheduler.test_console.overrides_title')} />
            </div>
            <button type="button" onClick={onReset} className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white/80 px-2.5 py-1 text-[11px] font-bold text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300">
              <RotateCcw size={12} /> {t('scheduler.test_console.reset_btn')}
            </button>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="space-y-1 text-xs">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('scheduler.test_console.mock_status_label')}
                <Tooltip text={t('scheduler.test_console.mock_status_tip')} ariaLabel={t('scheduler.test_console.mock_status_label')} />
              </span>
              <select value={mockServerStatus} onChange={(e) => onChangeMockServerStatus(e.target.value as MockServerStatus)} className={INPUT_CLS}>
                {MOCK_STATUS_OPTIONS.map((st) => (
                  <option key={st || 'actual'} value={st}>{t(`scheduler.test_console.status_${st || 'actual'}`)}</option>
                ))}
              </select>
            </label>

            <label className="space-y-1 text-xs">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('scheduler.test_console.mock_players_label')}
                <Tooltip text={t('scheduler.test_console.mock_players_tip')} ariaLabel={t('scheduler.test_console.mock_players_label')} />
              </span>
              <input type="number" min={0} max={100000} value={mockPlayerCount} onChange={(e) => onChangeMockPlayerCount(e.target.value)} placeholder={t('scheduler.test_console.actual_placeholder')} className={INPUT_CLS} />
            </label>

            <label className="space-y-1 text-xs">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('scheduler.test_console.mock_tps_label')}
                <Tooltip text={t('scheduler.test_console.mock_tps_tip')} ariaLabel={t('scheduler.test_console.mock_tps_label')} />
              </span>
              <input type="number" min={0} max={20} step="0.1" value={mockTps} onChange={(e) => onChangeMockTps(e.target.value)} placeholder={t('scheduler.test_console.actual_placeholder')} className={INPUT_CLS} />
            </label>

            <label className="space-y-1 text-xs">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('scheduler.test_console.mock_maintenance_label')}
                <Tooltip text={t('scheduler.test_console.mock_maintenance_tip')} ariaLabel={t('scheduler.test_console.mock_maintenance_label')} />
              </span>
              <select value={mockMaintenanceMode} onChange={(e) => onChangeMockMaintenanceMode(e.target.value as '' | 'true' | 'false')} className={INPUT_CLS}>
                <option value="">{t('scheduler.test_console.status_actual')}</option>
                <option value="true">{t('scheduler.test_console.maintenance_on')}</option>
                <option value="false">{t('scheduler.test_console.maintenance_off')}</option>
              </select>
            </label>

            <label className="space-y-1 text-xs sm:col-span-2">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('scheduler.test_console.mock_now_label')}
                <Tooltip text={t('scheduler.test_console.mock_now_tip')} ariaLabel={t('scheduler.test_console.mock_now_label')} />
              </span>
              <input type="datetime-local" value={simulatedNow} onChange={(e) => onChangeSimulatedNow(e.target.value)} className={INPUT_CLS} />
            </label>
          </div>

          <div className="space-y-1.5 pt-1">
            <div className="flex items-center gap-1.5">
              <span className="text-xs font-bold text-gray-700 dark:text-gray-200">{t('scheduler.test_console.mock_events_label')}</span>
              <Tooltip text={t('scheduler.test_console.mock_events_tip')} ariaLabel={t('scheduler.test_console.mock_events_label')} />
            </div>
            <div className="flex flex-wrap gap-1.5">
              {MOCK_EVENT_OPTIONS.map((evKey) => {
                const active = mockEvents.includes(evKey)
                return (
                  <button
                    key={evKey}
                    type="button"
                    onClick={() => onToggleMockEvent(evKey)}
                    className={`rounded-xl border px-2.5 py-1 text-[11px] font-bold transition ${
                      active
                        ? 'border-violet-400 bg-violet-100 text-violet-900 dark:border-violet-400 dark:bg-violet-900/40 dark:text-violet-100'
                        : 'border-pastel-blue/30 bg-white/80 text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300'
                    }`}
                  >
                    {t(`scheduler.test_console.event_${evKey.replace('.', '_')}`)}
                  </button>
                )
              })}
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-pastel-blue/25 bg-pastel-blue/5 p-3 dark:border-dream-border dark:bg-dream-bg/40 space-y-2">
          <p className="text-[11px] font-black text-gray-600 dark:text-gray-300">{t('scheduler.test_console.scenario_presets_label')}</p>
          <div className="flex flex-wrap gap-1.5">
            {DRY_RUN_SCENARIO_PRESETS.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  onChangeMockServerStatus(p.mockServerStatus)
                  onChangeMockPlayerCount(p.mockPlayerCount)
                  onChangeMockTps(p.mockTps)
                  onChangeMockMaintenanceMode(p.mockMaintenanceMode)
                  onChangeSimulatedNow(buildPresetLocalDatetime(p.hour, p.minute))
                }}
                className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-xs font-bold text-gray-700 shadow-sm transition hover:-translate-y-0.5 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200 dark:hover:bg-dream-bg"
              >
                {t(p.labelKey)}
              </button>
            ))}
          </div>
        </div>

        <div className="flex justify-end">
          <motion.button
            whileHover={{ scale: running || !selectedProfileId ? 1 : 1.02 }}
            whileTap={{ scale: running || !selectedProfileId ? 1 : 0.98 }}
            type="button"
            disabled={!selectedProfileId || running}
            onClick={onRun}
            className="btn-puffy-violet flex items-center gap-2 rounded-2xl px-6 py-3 text-sm font-black text-white shadow-btn disabled:cursor-not-allowed disabled:opacity-50"
          >
            {running ? <LoadingSpinner className="py-0" /> : <FlaskConical size={16} />}
            <Play size={14} />
            <span>{running ? t('scheduler.test_console.running_btn') : t('scheduler.test_console.run_btn')}</span>
          </motion.button>
        </div>
      </div>
    </div>
  )
}
