'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Starting with SectorTail and coming back after a crash. The limits appear once restarting is on.
 * JA: SectorTail と一緒に起動する設定と、クラッシュから立て直す設定。上限は、自動再起動がオンのときだけ表示する。
 */
import { HeartPulse } from 'lucide-react'
import { Setting } from '@/components/server/settings/SettingFocus'
import Field, { NumberInput } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  autoStartOnBoot: boolean
  autoRestartOnCrash: boolean
  maxCrashRestarts: number
  crashRestartDelaySec: number
  onChangeAutoStartOnBoot: (value: boolean) => void
  onChangeAutoRestartOnCrash: (value: boolean) => void
  onChangeMaxCrashRestarts: (value: number) => void
  onChangeCrashRestartDelaySec: (value: number) => void
  disabled: boolean
}

export default function ServerLifecycleSettingsCard({
  autoStartOnBoot, autoRestartOnCrash, maxCrashRestarts, crashRestartDelaySec,
  onChangeAutoStartOnBoot, onChangeAutoRestartOnCrash, onChangeMaxCrashRestarts, onChangeCrashRestartDelaySec, disabled,
}: Props) {
  const { t } = useI18n()
  return (
    <SectionCard title={t('server_settings.lifecycle_title')} icon={HeartPulse}>
      <Setting id="auto_start">
        <Switch checked={autoStartOnBoot} onChange={onChangeAutoStartOnBoot} disabled={disabled} label={t('server_settings.auto_start_on_boot')} description={t('server_settings.auto_start_on_boot_desc')} />
      </Setting>
      <Setting id="auto_restart">
        <Switch checked={autoRestartOnCrash} onChange={onChangeAutoRestartOnCrash} disabled={disabled} label={t('server_settings.auto_restart_on_crash')} description={t('server_settings.auto_restart_on_crash_desc')} />
      </Setting>
      {autoRestartOnCrash && (
        <div className="grid gap-4 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60 sm:grid-cols-2">
          <Field label={t('server_settings.max_crash_restarts')} hint={t('server_settings.max_crash_restarts_hint')}>
            <NumberInput value={maxCrashRestarts} onCommit={onChangeMaxCrashRestarts} min={1} max={10} fallback={3} disabled={disabled} />
          </Field>
          <Field label={t('server_settings.crash_restart_delay_sec')} hint={t('server_settings.crash_restart_delay_sec_hint')}>
            <NumberInput value={crashRestartDelaySec} onCommit={onChangeCrashRestartDelaySec} min={3} max={300} fallback={10} disabled={disabled} />
          </Field>
        </div>
      )}
    </SectionCard>
  )
}
