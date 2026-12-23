'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Configuration panel for the standalone Automation Dry-Run Simulator with explanatory tips and mock trigger overrides.
 * JA: 解説 Tips と仮想トリガー・環境オーバーライド入力を備えた独立オートメーション・ドライラン・シミュレーター操作パネル。
 */

import { FlaskConical, Play, RotateCcw, ShieldCheck } from 'lucide-react'
import { motion } from 'framer-motion'

import LoadingSpinner from '@/components/LoadingSpinner'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { AutomationDryRunState, MockServerStatus } from '@/hooks/useAutomationDryRun'
import { DRY_RUN_SCENARIO_PRESETS, buildPresetLocalDatetime } from './dryRunFormatters'
import { describeTrigger } from '@/lib/automation'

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
 * EN: Renders the sandbox simulator controls, tips banner, and mock runtime override inputs.
 * JA: サンドボックス検証の解説バナー、評価モード切替、および仮想ランタイム入力 UI を描画します。
 */
export default function AutomationDryRunSimulator({ sim }: { sim: AutomationDryRunState }) {
  const { t } = useI18n()

  return (
    <div className="space-y-4">
      <div className="card-puffy border-emerald-300/60 bg-emerald-50/70 p-4 dark:border-emerald-700/40 dark:bg-emerald-950/20">
        <div className="flex items-start gap-3">
          <ShieldCheck size={20} className="mt-0.5 shrink-0 text-emerald-600 dark:text-emerald-300" />
          <div className="space-y-1 text-xs leading-relaxed text-emerald-900 dark:text-emerald-100">
            <p className="font-black">{t('automation.test_console.tip_banner_title')}</p>
            <p>{t('automation.test_console.tip_banner_body')}</p>
          </div>
        </div>
      </div>

      <div className="card-puffy space-y-5 p-5">
        <div className="space-y-2">
          <div className="flex items-center gap-1.5">
            <label className="text-xs font-black text-gray-700 dark:text-gray-200">{t('automation.test_console.profile_select_label')}</label>
            <Tooltip text={t('automation.test_console.profile_select_tip')} ariaLabel={t('automation.test_console.profile_select_label')} />
          </div>
          <select
            value={sim.selectedProfileId}
            onChange={(e) => sim.setSelectedProfileId(e.target.value)}
            className={INPUT_CLS}
          >
            {sim.profiles.length === 0 && <option value="">{t('automation.no_profiles')}</option>}
            {sim.profiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.is_enabled ? t('automation.test_console.profile_enabled') : t('automation.test_console.profile_disabled')})
              </option>
            ))}
          </select>
          {sim.selectedProfile && (
            <p className="rounded-2xl bg-pastel-blue/20 px-3 py-2 font-mono text-[11px] text-gray-600 dark:bg-dream-bg dark:text-gray-300">
              {describeTrigger(t, sim.selectedProfile.trigger)}
            </p>
          )}
        </div>

        <div className="space-y-2">
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-black text-gray-700 dark:text-gray-200">{t('automation.test_console.eval_mode_label')}</span>
            <Tooltip text={t('automation.test_console.eval_mode_tip')} ariaLabel={t('automation.test_console.eval_mode_label')} />
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <button
              type="button"
              onClick={() => sim.setBypassConditions(false)}
              className={`rounded-2xl border px-3 py-2.5 text-left text-xs transition ${
                !sim.bypassConditions
                  ? 'border-pastel-purple bg-pastel-purple/20 font-bold text-gray-900 shadow-sm dark:border-pastel-purple/70 dark:bg-pastel-purple/20 dark:text-white'
                  : 'border-pastel-blue/30 bg-white/70 text-gray-600 dark:border-dream-border dark:bg-dream-surface/60 dark:text-gray-300'
              }`}
            >
              <p className="font-bold">{t('automation.test_console.eval_mode_standard')}</p>
              <p className="mt-0.5 text-[11px] opacity-80">{t('automation.test_console.eval_mode_standard_desc')}</p>
            </button>
            <button
              type="button"
              onClick={() => sim.setBypassConditions(true)}
              className={`rounded-2xl border px-3 py-2.5 text-left text-xs transition ${
                sim.bypassConditions
                  ? 'border-amber-400 bg-amber-100/70 font-bold text-amber-950 shadow-sm dark:border-amber-500/70 dark:bg-amber-950/40 dark:text-amber-100'
                  : 'border-pastel-blue/30 bg-white/70 text-gray-600 dark:border-dream-border dark:bg-dream-surface/60 dark:text-gray-300'
              }`}
            >
              <p className="font-bold">{t('automation.test_console.eval_mode_bypass')}</p>
              <p className="mt-0.5 text-[11px] opacity-80">{t('automation.test_console.eval_mode_bypass_desc')}</p>
            </button>
          </div>
        </div>

        <div className="space-y-3 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-4 dark:border-dream-border dark:bg-dream-surface/50">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <span className="text-xs font-black text-gray-800 dark:text-white">{t('automation.test_console.overrides_title')}</span>
              <Tooltip text={t('automation.test_console.overrides_tip')} ariaLabel={t('automation.test_console.overrides_title')} />
            </div>
            <button type="button" onClick={sim.resetOverrides} className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white/80 px-2.5 py-1 text-[11px] font-bold text-gray-600 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300">
              <RotateCcw size={12} /> {t('automation.test_console.reset_btn')}
            </button>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <label className="space-y-1 text-xs">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('automation.test_console.mock_status_label')}
                <Tooltip text={t('automation.test_console.mock_status_tip')} ariaLabel={t('automation.test_console.mock_status_label')} />
              </span>
              <select value={sim.mockServerStatus} onChange={(e) => sim.setMockServerStatus(e.target.value as MockServerStatus)} className={INPUT_CLS}>
                {MOCK_STATUS_OPTIONS.map((st) => (
                  <option key={st || 'actual'} value={st}>{t(`automation.test_console.status_${st || 'actual'}`)}</option>
                ))}
              </select>
            </label>

            <label className="space-y-1 text-xs">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('automation.test_console.mock_players_label')}
                <Tooltip text={t('automation.test_console.mock_players_tip')} ariaLabel={t('automation.test_console.mock_players_label')} />
              </span>
              <input type="number" min={0} max={100000} value={sim.mockPlayerCount} onChange={(e) => sim.setMockPlayerCount(e.target.value)} placeholder={t('automation.test_console.actual_placeholder')} className={INPUT_CLS} />
            </label>

            <label className="space-y-1 text-xs">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('automation.test_console.mock_tps_label')}
                <Tooltip text={t('automation.test_console.mock_tps_tip')} ariaLabel={t('automation.test_console.mock_tps_label')} />
              </span>
              <input type="number" min={0} max={20} step="0.1" value={sim.mockTps} onChange={(e) => sim.setMockTps(e.target.value)} placeholder={t('automation.test_console.actual_placeholder')} className={INPUT_CLS} />
            </label>

            <label className="space-y-1 text-xs">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('automation.test_console.mock_maintenance_label')}
                <Tooltip text={t('automation.test_console.mock_maintenance_tip')} ariaLabel={t('automation.test_console.mock_maintenance_label')} />
              </span>
              <select value={sim.mockMaintenanceMode} onChange={(e) => sim.setMockMaintenanceMode(e.target.value as '' | 'true' | 'false')} className={INPUT_CLS}>
                <option value="">{t('automation.test_console.status_actual')}</option>
                <option value="true">{t('automation.test_console.maintenance_on')}</option>
                <option value="false">{t('automation.test_console.maintenance_off')}</option>
              </select>
            </label>

            <label className="space-y-1 text-xs sm:col-span-2">
              <span className="flex items-center gap-1 font-bold text-gray-700 dark:text-gray-200">
                {t('automation.test_console.mock_now_label')}
                <Tooltip text={t('automation.test_console.mock_now_tip')} ariaLabel={t('automation.test_console.mock_now_label')} />
              </span>
              <input type="datetime-local" value={sim.simulatedNow} onChange={(e) => sim.setSimulatedNow(e.target.value)} className={INPUT_CLS} />
            </label>
          </div>

          <div className="space-y-1.5 pt-1">
            <div className="flex items-center gap-1.5">
              <span className="text-xs font-bold text-gray-700 dark:text-gray-200">{t('automation.test_console.mock_events_label')}</span>
              <Tooltip text={t('automation.test_console.mock_events_tip')} ariaLabel={t('automation.test_console.mock_events_label')} />
            </div>
            <div className="flex flex-wrap gap-1.5">
              {sim.eventOptions.length === 0 && (
                <p className="text-[11px] text-gray-400 dark:text-gray-400">{t('automation.test_console.no_mock_events')}</p>
              )}
              {sim.eventOptions.map((evKey) => {
                const active = sim.mockEvents.includes(evKey)
                return (
                  <button
                    key={evKey}
                    type="button"
                    onClick={() => sim.toggleMockEvent(evKey)}
                    className={`rounded-xl border px-2.5 py-1 text-[11px] font-bold transition ${
                      active
                        ? 'border-violet-400 bg-violet-100 text-violet-900 dark:border-violet-400 dark:bg-violet-900/40 dark:text-violet-100'
                        : 'border-pastel-blue/30 bg-white/80 text-gray-600 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300'
                    }`}
                  >
                    {t(`automation.event.${evKey}`)}
                  </button>
                )
              })}
            </div>
            {sim.mockEvents.length > 0 && (
              <input
                value={sim.mockEventValue}
                onChange={(e) => sim.setMockEventValue(e.target.value)}
                aria-label={t('automation.test_console.mock_event_value')}
                placeholder={t('automation.test_console.mock_event_value')}
                className={INPUT_CLS}
              />
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-pastel-blue/25 bg-pastel-blue/5 p-3 dark:border-dream-border dark:bg-dream-bg/40 space-y-2">
          <p className="text-[11px] font-black text-gray-600 dark:text-gray-300">{t('automation.test_console.scenario_presets_label')}</p>
          <div className="flex flex-wrap gap-1.5">
            {DRY_RUN_SCENARIO_PRESETS.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  sim.setMockServerStatus(p.mockServerStatus)
                  sim.setMockPlayerCount(p.mockPlayerCount)
                  sim.setMockTps(p.mockTps)
                  sim.setMockMaintenanceMode(p.mockMaintenanceMode)
                  sim.setSimulatedNow(buildPresetLocalDatetime(p.hour, p.minute))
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
            whileHover={{ scale: sim.running || !sim.selectedProfileId ? 1 : 1.02 }}
            whileTap={{ scale: sim.running || !sim.selectedProfileId ? 1 : 0.98 }}
            type="button"
            disabled={!sim.selectedProfileId || sim.running}
            onClick={sim.executeDryRun}
            className="btn-puffy-violet flex items-center gap-2 rounded-2xl px-6 py-3 text-sm font-black text-white shadow-btn disabled:cursor-not-allowed disabled:opacity-50"
          >
            {sim.running ? <LoadingSpinner className="py-0" /> : <FlaskConical size={16} />}
            <Play size={14} />
            <span>{sim.running ? t('automation.test_console.running_btn') : t('automation.test_console.run_btn')}</span>
          </motion.button>
        </div>
      </div>
    </div>
  )
}
