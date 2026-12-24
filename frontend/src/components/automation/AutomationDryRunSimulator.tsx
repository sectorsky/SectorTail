'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Configuration panel for the standalone Automation Dry-Run Simulator with explanatory tips and mock trigger overrides.
 * JA: 解説 Tips と仮想トリガー・環境オーバーライド入力を備えた独立オートメーション・ドライラン・シミュレーター操作パネル。
 */

import { Play, RotateCcw } from 'lucide-react'
import AdvancedSection from '@/components/ui/AdvancedSection'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import type { AutomationDryRunState, MockServerStatus } from '@/hooks/useAutomationDryRun'
import { describeTrigger } from '@/lib/automation'
import { cn } from '@/lib/utils'
import { buildPresetLocalDatetime, DRY_RUN_SCENARIO_PRESETS } from './dryRunFormatters'

const MOCK_STATUS_OPTIONS: MockServerStatus[] = [
  '',
  'running',
  'stopped',
  'starting',
  'stopping',
  'crashed',
  'error',
]

export default function AutomationDryRunSimulator({ sim }: { sim: AutomationDryRunState }) {
  const { t } = useI18n()
  const { timezone } = useAppSettings()

  return (
    <div className="card-puffy space-y-5 p-5">
      <Field
        label={t('automation.test_console.profile_select_label')}
        hint={sim.selectedProfile && `${t('automation.tab_trigger')}: ${describeTrigger(t, sim.selectedProfile.trigger, { globalTimezone: timezone })}`}
      >
        <select value={sim.selectedProfileId} onChange={(e) => sim.setSelectedProfileId(e.target.value)} className={INPUT_CLASS}>
          {sim.profiles.length === 0 && <option value="">{t('automation.no_profiles')}</option>}
          {sim.profiles.map((profile) => (
            <option key={profile.id} value={profile.id}>{profile.name}{profile.is_enabled ? '' : ` (${t('automation.disabled')})`}</option>
          ))}
        </select>
      </Field>
      <Switch checked={sim.bypassConditions} onChange={sim.setBypassConditions} label={t('automation.test_console.bypass_conditions')} description={t('automation.test_console.bypass_hint')} />

      <AdvancedSection title={t('automation.test_console.overrides_title')} contents={[t('automation.test_console.overrides_hint')]}>
        <div className="flex flex-wrap items-center gap-2">
          {DRY_RUN_SCENARIO_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => {
                sim.setMockServerStatus(preset.mockServerStatus)
                sim.setMockPlayerCount(preset.mockPlayerCount)
                sim.setMockTps(preset.mockTps)
                sim.setMockMaintenanceMode(preset.mockMaintenanceMode)
                sim.setSimulatedNow(buildPresetLocalDatetime(preset.hour, preset.minute))
              }}
              className="btn-plain min-h-10 px-3.5 text-sm"
            >
              {t(preset.labelKey)}
            </button>
          ))}
          <button type="button" onClick={sim.resetOverrides} className="inline-flex min-h-10 items-center gap-1.5 px-2 text-sm font-bold text-blue-600 hover:underline dark:text-dream-neon-blue">
            <RotateCcw size={16} aria-hidden="true" /> {t('automation.test_console.reset_btn')}
          </button>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('automation.test_console.mock_status_label')}>
            <select value={sim.mockServerStatus} onChange={(e) => sim.setMockServerStatus(e.target.value as MockServerStatus)} className={INPUT_CLASS}>
              {MOCK_STATUS_OPTIONS.map((status) => <option key={status || 'actual'} value={status}>{t(`automation.test_console.status_${status || 'actual'}`)}</option>)}
            </select>
          </Field>
          <Field label={t('automation.test_console.mock_players_label')}>
            <input type="number" min={0} max={100000} value={sim.mockPlayerCount} onChange={(e) => sim.setMockPlayerCount(e.target.value)} placeholder={t('automation.test_console.actual_placeholder')} className={INPUT_CLASS} />
          </Field>
          <Field label={t('automation.test_console.mock_tps_label')}>
            <input type="number" min={0} max={20} step="0.1" value={sim.mockTps} onChange={(e) => sim.setMockTps(e.target.value)} placeholder={t('automation.test_console.actual_placeholder')} className={INPUT_CLASS} />
          </Field>
          <Field label={t('automation.test_console.mock_maintenance_label')}>
            <select value={sim.mockMaintenanceMode} onChange={(e) => sim.setMockMaintenanceMode(e.target.value as '' | 'true' | 'false')} className={INPUT_CLASS}>
              <option value="">{t('automation.test_console.status_actual')}</option>
              <option value="true">{t('automation.test_console.maintenance_on')}</option>
              <option value="false">{t('automation.test_console.maintenance_off')}</option>
            </select>
          </Field>
          <Field label={t('automation.test_console.mock_now_label')} className="sm:col-span-2">
            <input type="datetime-local" value={sim.simulatedNow} onChange={(e) => sim.setSimulatedNow(e.target.value)} className={INPUT_CLASS} />
          </Field>
        </div>
        {sim.eventOptions.length > 0 && (
          <div className="space-y-2.5">
            <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('automation.test_console.mock_events_label')}</p>
            <div className="flex flex-wrap gap-2">
              {sim.eventOptions.map((event) => (
                <button key={event} type="button" aria-pressed={sim.mockEvents.includes(event)} onClick={() => sim.toggleMockEvent(event)} className={cn('min-h-10 px-3.5 text-sm', sim.mockEvents.includes(event) ? 'btn-puffy' : 'btn-plain')}>
                  {t(`automation.event.${event}`)}
                </button>
              ))}
            </div>
            {sim.mockEvents.length > 0 && (
              <input value={sim.mockEventValue} onChange={(e) => sim.setMockEventValue(e.target.value)} aria-label={t('automation.test_console.mock_event_value')} placeholder={t('automation.test_console.mock_event_value')} className={INPUT_CLASS} />
            )}
          </div>
        )}
      </AdvancedSection>

      <button type="button" disabled={!sim.selectedProfileId || sim.running} onClick={sim.executeDryRun} className="btn-puffy inline-flex min-h-12 w-full items-center justify-center gap-2 px-6 text-base disabled:opacity-50">
        <Play size={18} aria-hidden="true" /> {t(sim.running ? 'automation.test_console.running_btn' : 'automation.test_console.run_btn')}
      </button>
    </div>
  )
}
