/**
 * SchedulerProfileModal のロジック (state 管理 / 定義データ取得 / 変換) を分離したカスタムフック。
 * UI 部 (.tsx) を 300 行以内に収めるための責務分割。
 */
'use client'
import { useEffect, useMemo, useState } from 'react'
import { schedulerApi } from '@/lib/api'
import {
  defaultProfileConfig,
  migrateTriggerConfig,
  serializeProfileConfig,
  parseCronToFields,
  type NormalizedProfileConfig,
  type SchedulerDefinitions,
} from '@/lib/scheduler'

export interface SchedulerFormState {
  name: string
  is_enabled: boolean
  config: NormalizedProfileConfig
  tasks: any[]
}

export function useSchedulerProfileForm(profile: any, serverId?: string) {
  const [state, setState] = useState<SchedulerFormState>(() => ({
    name: profile?.name || '',
    is_enabled: profile?.is_enabled ?? true,
    config: profile
      ? migrateTriggerConfig(profile.trigger_type, profile.trigger_config, serverId)
      : defaultProfileConfig(serverId),
    tasks: profile?.tasks ? safeJsonArray(profile.tasks) : [],
  }))
  const [definitions, setDefinitions] = useState<SchedulerDefinitions | null>(null)
  const [defsError, setDefsError] = useState<string | null>(null)

  useEffect(() => {
    setState({
      name: profile?.name || '',
      is_enabled: profile?.is_enabled ?? true,
      config: profile
        ? migrateTriggerConfig(profile.trigger_type, profile.trigger_config, serverId)
        : defaultProfileConfig(serverId),
      tasks: profile?.tasks ? safeJsonArray(profile.tasks) : [],
    })
  }, [profile, serverId])

  useEffect(() => {
    let cancelled = false
    const run = async () => {
      try {
        const res = await schedulerApi.definitions()
        if (!cancelled) setDefinitions(res.data)
      } catch {
        if (!cancelled) setDefsError('failed_to_load_definitions')
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [])

  const update = (patch: Partial<SchedulerFormState>) => setState((cur) => ({ ...cur, ...patch }))
  const updateConfig = (patch: Partial<NormalizedProfileConfig>) =>
    setState((cur) => ({ ...cur, config: { ...cur.config, ...patch } }))

  const buildSubmitPayload = () => {
    // schedule.builder_state は再編集のために保存する
    const cfg = { ...state.config }
    cfg.schedule = {
      ...cfg.schedule,
      builder_state: cfg.schedule.builder_state || {
        mode: 'easy',
        fields: parseCronToFields(cfg.schedule.cron, cfg.schedule.seconds, cfg.schedule.year),
      },
    }
    return {
      name: state.name,
      trigger_type: 'composite',
      trigger_config: serializeProfileConfig(cfg),
      tasks: JSON.stringify(state.tasks),
      is_enabled: state.is_enabled,
    }
  }

  const presetOptions = useMemo(() => definitions?.cron_presets ?? [], [definitions])

  return { state, definitions, defsError, presetOptions, update, updateConfig, buildSubmitPayload }
}

function safeJsonArray(raw: string): any[] {
  try {
    const parsed = JSON.parse(raw || '[]')
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}
