'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook encapsulating state management, definitions fetching, and payload building for scheduler profiles.
 * JA: スケジューラプロファイルの state 管理、定義情報フェッチ、およびペイロード変換を統括するカスタムフック。
 */

import { useEffect, useMemo, useState } from 'react'
import { discordCredentialsApi, schedulerApi } from '@/lib/api'
import {
  defaultProfileConfig,
  migrateTaskArray,
  migrateTriggerConfig,
  parseCronToFields,
  serializeProfileConfig,
  serializeTaskArray,
  validateProfileForm,
  FALLBACK_TASK_META,
  FALLBACK_DISCORD_TEMPLATES,
  type DiscordCredentialSetSafe,
  type DiscordTemplateDef,
  type NormalizedProfileConfig,
  type SchedulerDefinitions,
  type SchedulerProfileLite,
  type SchedulerTaskItem,
  type TaskCommonMetaDefaults,
} from '@/lib/scheduler'

export type SchedulerModalTab = 'basic' | 'schedule' | 'conditions' | 'execution' | 'tasks'

export interface SchedulerFormState {
  name: string
  is_enabled: boolean
  config: NormalizedProfileConfig
  tasks: SchedulerTaskItem[]
}

export function useSchedulerProfileForm(profile: any, serverId?: string) {
  const initialMeta: TaskCommonMetaDefaults = FALLBACK_TASK_META

  const [state, setState] = useState<SchedulerFormState>(() => ({
    name: profile?.name || '',
    is_enabled: profile?.is_enabled ?? true,
    config: profile
      ? migrateTriggerConfig(profile.trigger_type, profile.trigger_config, serverId)
      : defaultProfileConfig(serverId),
    tasks: migrateTaskArray(
      safeJsonArray(profile?.tasks || '[]'),
      initialMeta,
      serverId ?? null,
    ),
  }))
  const [definitions, setDefinitions] = useState<SchedulerDefinitions | null>(null)
  const [defsError, setDefsError] = useState<string | null>(null)

  // EN: State for auxiliary selector data (Discord credentials, scheduler profiles).
  // JA: 補助セレクター用データ（Discord資格情報セット、スケジューラープロファイル）の状態。
  const [credentials, setCredentials] = useState<DiscordCredentialSetSafe[]>([])
  const [schedulerProfiles, setSchedulerProfiles] = useState<SchedulerProfileLite[]>([])

  useEffect(() => {
    setState({
      name: profile?.name || '',
      is_enabled: profile?.is_enabled ?? true,
      config: profile
        ? migrateTriggerConfig(profile.trigger_type, profile.trigger_config, serverId)
        : defaultProfileConfig(serverId),
      tasks: migrateTaskArray(
        safeJsonArray(profile?.tasks || '[]'),
        initialMeta,
        serverId ?? null,
      ),
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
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

  // EN: Fetch Discord credential sets available for task configuration.
  // JA: タスク設定で利用可能な Discord 資格情報セットを取得する。
  useEffect(() => {
    let cancelled = false
    const run = async () => {
      try {
        const res = await discordCredentialsApi.listForTask(
          serverId ? { server_id: serverId } : {},
        )
        if (!cancelled) {
          const data = Array.isArray(res.data) ? res.data : []
          setCredentials(data as DiscordCredentialSetSafe[])
        }
      } catch {
        if (!cancelled) setCredentials([])
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [serverId])

  // EN: Fetch scheduler profiles for target_profile_id dropdown options.
  // JA: target_profile_id 選択肢用のスケジューラープロファイルを取得する。
  useEffect(() => {
    let cancelled = false
    const run = async () => {
      try {
        // 全体管理画面 (serverId 無し) では全プロファイル、サーバー単位画面では
        // 自分のサーバー + 全体プロファイル の両方を見せる
        const reqs = serverId
          ? [schedulerApi.listProfiles(serverId), schedulerApi.listProfiles()]
          : [schedulerApi.listProfiles()]
        const results = await Promise.all(reqs)
        const merged: SchedulerProfileLite[] = []
        const seen = new Set<string>()
        for (const r of results) {
          const arr = Array.isArray(r.data) ? r.data : []
          for (const p of arr) {
            if (!p || !p.id || seen.has(p.id)) continue
            seen.add(p.id)
            merged.push({
              id: p.id,
              name: p.name,
              server_id: p.server_id ?? null,
              is_enabled: !!p.is_enabled,
            })
          }
        }
        if (!cancelled) setSchedulerProfiles(merged)
      } catch {
        if (!cancelled) setSchedulerProfiles([])
      }
    }
    void run()
    return () => {
      cancelled = true
    }
  }, [serverId])

  const update = (patch: Partial<SchedulerFormState>) => setState((cur) => ({ ...cur, ...patch }))
  const updateConfig = (patch: Partial<NormalizedProfileConfig>) =>
    setState((cur) => ({ ...cur, config: { ...cur.config, ...patch } }))
  const replaceFormState = (next: SchedulerFormState) => setState(next)

  const taskDefs = useMemo(() => definitions?.tasks ?? [], [definitions])
  const taskCategories = useMemo(() => definitions?.task_categories ?? [], [definitions])
  const taskMeta = useMemo<TaskCommonMetaDefaults>(
    () => definitions?.task_default_meta ?? FALLBACK_TASK_META,
    [definitions],
  )
  const discordTemplates = useMemo<DiscordTemplateDef[]>(
    () =>
      (definitions as any)?.discord_templates &&
      Array.isArray((definitions as any).discord_templates) &&
      (definitions as any).discord_templates.length
        ? ((definitions as any).discord_templates as DiscordTemplateDef[])
        : FALLBACK_DISCORD_TEMPLATES,
    [definitions],
  )

  const buildSubmitPayload = () => {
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
      tasks: JSON.stringify(serializeTaskArray(state.tasks, taskDefs)),
      is_enabled: state.is_enabled,
    }
  }

  const presetOptions = useMemo(() => definitions?.cron_presets ?? [], [definitions])

  const validateForm = (
    t: (k: string, p?: Record<string, string | number>) => string,
  ): { error: string | null; tab?: SchedulerModalTab } =>
    validateProfileForm({
      name: state.name,
      config: state.config,
      tasks: state.tasks,
      serverId,
      taskDefs,
      credentials,
      t,
    })

  return {
    state,
    definitions,
    defsError,
    presetOptions,
    taskDefs,
    taskCategories,
    taskMeta,
    credentials,
    schedulerProfiles,
    discordTemplates,
    update,
    updateConfig,
    replaceFormState,
    buildSubmitPayload,
    validateForm,
  }
}

function safeJsonArray(raw: string): any[] {
  try {
    const parsed = JSON.parse(raw || '[]')
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}
