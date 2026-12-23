'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Form state, reference data, live preview, and payload building for the automation editor.
 * JA: オートメーション編集画面の入力状態・参照データ・ライブプレビュー・送信内容の生成を担うフック。
 */

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { automationApi, discordCredentialsApi } from '@/lib/api'
import {
  defaultConditions,
  defaultExecutionControl,
  defaultNotificationMode,
  defaultTrigger,
  FALLBACK_DISCORD_TEMPLATES,
  FALLBACK_TASK_META,
  migrateTaskArray,
  serializeTaskArray,
  validateProfileForm,
  type Automation,
  type AutomationDefinition,
  type AutomationDefinitions,
  type AutomationFormTabId,
  type AutomationPayload,
  type AutomationPreview,
  type AutomationProfileLite,
  type AutomationTaskItem,
  type AutomationTrigger,
  type DiscordCredentialSetSafe,
  type NotificationCenterMode,
  type TriggerType,
} from '@/lib/automation'

const PREVIEW_DEBOUNCE_MS = 300

export interface AutomationFormState {
  name: string
  is_enabled: boolean
  notification_center_mode: NotificationCenterMode
  definition: AutomationDefinition
  tasks: AutomationTaskItem[]
}

/**
 * EN: Build an empty form for the chosen trigger type.
 * JA: 選択したトリガー種別に応じた空のフォーム状態を生成する。
 */
export function blankFormState(type: TriggerType, targetServerId = ''): AutomationFormState {
  return {
    name: '',
    is_enabled: true,
    notification_center_mode: defaultNotificationMode(type),
    definition: {
      trigger: defaultTrigger(type, targetServerId),
      conditions: defaultConditions(),
      execution: defaultExecutionControl(),
    },
    tasks: [],
  }
}

function stateFromAutomation(automation: Automation, serverId?: string): AutomationFormState {
  return {
    name: automation.name,
    is_enabled: automation.is_enabled,
    notification_center_mode: automation.notification_center_mode,
    definition: { trigger: automation.trigger, conditions: automation.conditions, execution: automation.execution },
    tasks: migrateTaskArray(automation.tasks, FALLBACK_TASK_META, serverId ?? null),
  }
}

export function useAutomationProfileForm(automation: Automation | null, serverId?: string) {
  const [state, setState] = useState<AutomationFormState>(() =>
    automation ? stateFromAutomation(automation, serverId) : blankFormState('schedule'),
  )
  const [modeTouched, setModeTouched] = useState(Boolean(automation))
  const [definitions, setDefinitions] = useState<AutomationDefinitions | null>(null)
  const [defsError, setDefsError] = useState(false)
  const [credentials, setCredentials] = useState<DiscordCredentialSetSafe[]>([])
  const [automationProfiles, setAutomationProfiles] = useState<AutomationProfileLite[]>([])
  const [preview, setPreview] = useState<AutomationPreview | null>(null)
  const [previewError, setPreviewError] = useState(false)

  useEffect(() => {
    let active = true
    automationApi
      .definitions()
      .then((res) => { if (active) setDefinitions(res.data) })
      .catch(() => { if (active) setDefsError(true) })
    discordCredentialsApi
      .listForTask(serverId ? { server_id: serverId } : {})
      .then((res) => { if (active) setCredentials(Array.isArray(res.data) ? res.data : []) })
      .catch(() => { if (active) setCredentials([]) })

    // EN: Server automations may refer to their own server's and global automations; either list may be forbidden.
    // JA: サーバー単位では自サーバーと全体の両方を参照できる。権限により片方だけ取得できない場合がある。
    const scopes = serverId ? [serverId, undefined] : [undefined]
    Promise.allSettled(scopes.map((scope) => automationApi.list(scope))).then((results) => {
      if (!active) return
      const items = results.flatMap((r) => (r.status === 'fulfilled' && Array.isArray(r.value.data) ? r.value.data : []))
      setAutomationProfiles(
        items.map(({ id, name, server_id, is_enabled }) => ({ id, name, server_id, is_enabled })),
      )
    })
    return () => { active = false }
  }, [serverId])

  const { definition, tasks } = state
  useEffect(() => {
    let active = true
    const timer = setTimeout(() => {
      automationApi
        .preview({ ...definition, tasks: serializeTaskArray(tasks), server_id: serverId ?? null, count: 5 })
        .then((res) => {
          if (!active) return
          setPreview(res.data)
          setPreviewError(false)
        })
        .catch(() => { if (active) setPreviewError(true) })
    }, PREVIEW_DEBOUNCE_MS)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [definition, tasks, serverId])

  const update = useCallback((patch: Partial<AutomationFormState>) => {
    if (patch.notification_center_mode) setModeTouched(true)
    setState((cur) => ({ ...cur, ...patch }))
  }, [])

  const updateDefinition = useCallback((patch: Partial<AutomationDefinition>) => {
    setState((cur) => ({ ...cur, definition: { ...cur.definition, ...patch } }))
  }, [])

  // EN: Keep the other trigger's input so switching back and forth never discards it.
  // JA: 種別を行き来しても入力が失われないよう、もう一方のトリガー設定を保持する。
  const otherTrigger = useRef<AutomationTrigger | null>(null)

  /**
   * EN: Switch the trigger type, moving the notification default along unless the user already chose one.
   * JA: トリガー種別を切り替える。利用者が通知表示を選んでいなければ、初期値も連動させる。
   */
  const changeTriggerType = (type: TriggerType, targetServerId = '') => {
    const current = state.definition.trigger
    if (current.type === type) return
    const trigger = otherTrigger.current ?? defaultTrigger(type, targetServerId)
    otherTrigger.current = current
    setState((cur) => ({
      ...cur,
      notification_center_mode: modeTouched ? cur.notification_center_mode : defaultNotificationMode(type),
      definition: { ...cur.definition, trigger },
    }))
  }

  const replaceFormState = (next: AutomationFormState) => {
    otherTrigger.current = null
    setModeTouched(false)
    setState(next)
  }

  const taskDefs = useMemo(() => definitions?.tasks ?? [], [definitions])
  const templates = (definitions as { discord_templates?: typeof FALLBACK_DISCORD_TEMPLATES } | null)?.discord_templates

  const buildSubmitPayload = (): AutomationPayload => ({
    name: state.name.trim(),
    ...state.definition,
    tasks: serializeTaskArray(state.tasks, taskDefs),
    is_enabled: state.is_enabled,
    notification_center_mode: state.notification_center_mode,
  })

  const validateForm = (
    t: (k: string, p?: Record<string, string | number>) => string,
  ): { error: string | null; tab?: AutomationFormTabId } =>
    validateProfileForm({
      name: state.name,
      definition: state.definition,
      definitions,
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
    taskDefs,
    taskCategories: definitions?.task_categories ?? [],
    taskMeta: definitions?.task_default_meta ?? FALLBACK_TASK_META,
    credentials,
    automationProfiles,
    discordTemplates: templates?.length ? templates : FALLBACK_DISCORD_TEMPLATES,
    preview,
    previewError,
    update,
    updateDefinition,
    changeTriggerType,
    replaceFormState,
    buildSubmitPayload,
    validateForm,
  }
}

export type AutomationForm = ReturnType<typeof useAutomationProfileForm>
