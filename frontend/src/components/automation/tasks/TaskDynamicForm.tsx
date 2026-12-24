'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Dynamic parameter form renderer constructing responsive 2-column task fields from schema definitions.
 * JA: スキーマ定義に基づきレスポンシブ 2 カラム構成のタスクパラメータ入力欄を描画する動的フォーム。
 */

import { ChevronDown, ChevronRight } from 'lucide-react'
import { useEffect, useId, useMemo, useRef, useState } from 'react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  FALLBACK_DISCORD_TEMPLATES,
  applyDiscordTemplate,
  findDiscordTemplate,
} from '@/lib/automation/discordTemplates'
import { isShowWhenSatisfied, splitBasicAdvanced } from '@/lib/automation/taskDefinitions'
import type {
  DiscordCredentialSetSafe,
  DiscordTemplateDef,
  AutomationProfileLite,
  AutomationTaskItem,
  TaskDefinition,
  TaskFieldDef,
} from '@/lib/automation/taskTypes'
import { isCompactAutomationTaskField } from '@/lib/automationUi'

import DiscordSendTaskEnhancer from './DiscordSendTaskEnhancer'
import NonDiscordTaskPresetsBar from './NonDiscordTaskPresetsBar'
import TaskFieldRow, { computeChannelIdHelper } from './TaskFieldRow'
import { useWorldResetTargets } from './useWorldResetTargets'
import WorldResetTaskNotes from './WorldResetTaskNotes'

interface Props {
  task: AutomationTaskItem
  definition: TaskDefinition
  servers: any[]
  backupProfiles: any[]
  fields: TaskFieldDef[]
  credentials: DiscordCredentialSetSafe[]
  automationProfiles: AutomationProfileLite[]
  discordTemplates: DiscordTemplateDef[]
  onParamChange: (key: string, value: any) => void
  onParamsReplace?: (next: Record<string, any>) => void
  onServerIdChange: (value: string) => void
}

export default function TaskDynamicForm({
  task,
  definition,
  servers,
  backupProfiles,
  fields,
  credentials,
  automationProfiles,
  discordTemplates,
  onParamChange,
  onParamsReplace,
  onServerIdChange,
}: Props) {
  const { t } = useI18n()
  const [showAdvanced, setShowAdvanced] = useState(false)
  const advancedPanelId = useId()
  const isDiscordSend = definition.task_type === 'discord_send'
  const isWorldReset = definition.task_type === 'world_reset'

  const effectiveBackups = useMemo(() => {
    if (!task.server_id) return backupProfiles
    return backupProfiles.filter((bp: any) => bp.server_id === task.server_id)
  }, [backupProfiles, task.server_id])

  const replaceParams = (nextParams: Record<string, any>) => {
    if (onParamsReplace) {
      onParamsReplace(nextParams)
      return
    }
    for (const [k, v] of Object.entries(nextParams)) {
      if ((task.params || {})[k] !== v) onParamChange(k, v)
    }
  }

  const worldTargets = useWorldResetTargets(isWorldReset ? task.server_id || task.params?.server_id : null, task.params || {}, replaceParams)
  const isBedrockReset = isWorldReset && worldTargets.isBedrock

  // EN: Hide the legacy template dropdown on discord_send because DiscordTemplateBar replaces it cleanly.
  // JA: discord_send では共通 DiscordTemplateBar へ一本化するため重複する旧 template 項目を非表示にする。
  const visibleFields = useMemo(
    () =>
      fields.filter((f) => {
        if (isDiscordSend && f.name === 'template') return false
        if (isBedrockReset && (f.name === 'targets' || f.name === 'keep_player_data')) return false
        return isShowWhenSatisfied(f.show_when, task.params || {})
      }),
    [fields, isDiscordSend, isBedrockReset, task.params],
  )
  const { basic, advanced } = useMemo(
    () => splitBasicAdvanced(visibleFields),
    [visibleFields],
  )

  const prevTemplateRef = useRef<string>(String(task.params?.template || ''))
  useEffect(() => {
    if (!isDiscordSend) return
    const cur = String(task.params?.template || '')
    if (cur === prevTemplateRef.current) return
    prevTemplateRef.current = cur
    if (!cur) return
    const tplList = discordTemplates?.length ? discordTemplates : FALLBACK_DISCORD_TEMPLATES
    const tpl = findDiscordTemplate(tplList, cur)
    if (!tpl) return
    const nextParams = applyDiscordTemplate(tpl, task.params || {}, t)
    if (onParamsReplace) {
      onParamsReplace(nextParams)
    } else {
      for (const [k, v] of Object.entries(nextParams)) {
        if ((task.params || {})[k] !== v) onParamChange(k, v)
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [task.params?.template])

  const channelIdHelper = useMemo(
    () => computeChannelIdHelper(task, credentials, t),
    [task, credentials, t],
  )

  if (visibleFields.length === 0) {
    return (
      <p className="rounded-2xl bg-pastel-blue/10 px-3 py-2 text-xs text-gray-500 dark:bg-dream-bg dark:text-gray-400">
        {t('automation.task_no_fields')}
      </p>
    )
  }

  const renderField = (field: TaskFieldDef) => (
    <div
      key={field.name}
      className={isCompactAutomationTaskField(field) ? 'min-w-0' : 'min-w-0 md:col-span-2'}
    >
      <TaskFieldRow
        field={field}
        task={task}
        servers={servers}
        backupProfiles={effectiveBackups}
        credentials={credentials}
        automationProfiles={automationProfiles}
        channelIdHelper={channelIdHelper}
        worldTargets={worldTargets}
        onParamChange={onParamChange}
        onServerIdChange={onServerIdChange}
      />
    </div>
  )

  const fieldsBlock = (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
        {basic.map(renderField)}
      </div>

      {advanced.length > 0 && (
        <div className="rounded-2xl border border-pastel-blue/25 bg-white/40 p-2.5 dark:border-dream-border dark:bg-dream-bg/40">
          <div className="flex w-full items-center gap-1 px-1 py-0.5 text-[11px] font-black text-gray-500 dark:text-gray-300">
            <button
              type="button"
              onClick={() => setShowAdvanced((v) => !v)}
              aria-expanded={showAdvanced}
              aria-controls={advancedPanelId}
              className="-mx-1 -my-0.5 flex flex-1 items-center gap-1 rounded-xl px-1.5 py-1 text-left transition hover:bg-pastel-blue/20 dark:hover:bg-dream-surface"
            >
              {showAdvanced ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
              <span>{t('automation.task_advanced_section')}</span>
            </button>
            <Tooltip text={t('automation.task_advanced_section_tip')} />
          </div>
          {showAdvanced && (
            <div id={advancedPanelId} className="mt-2.5 grid grid-cols-1 gap-2.5 md:grid-cols-2">
              {advanced.map(renderField)}
            </div>
          )}
        </div>
      )}
    </div>
  )

  return (
    <div className="space-y-2.5">
      {isDiscordSend ? (
        <DiscordSendTaskEnhancer
          task={task}
          servers={servers}
          onReplaceParams={replaceParams}
        >
          {fieldsBlock}
        </DiscordSendTaskEnhancer>
      ) : (
        <>
          <NonDiscordTaskPresetsBar
            task={task}
            onParamChange={onParamChange}
            onParamsReplace={replaceParams}
          />
          {fieldsBlock}
          {isWorldReset && <WorldResetTaskNotes params={task.params || {}} isBedrock={isBedrockReset} />}
        </>
      )}

      {!definition.implemented && (
        <p className="rounded-2xl bg-amber-50 px-3 py-2 text-[11px] text-amber-700 dark:bg-amber-500/10 dark:text-amber-200">
          {t('automation.task_pending_impl')}
        </p>
      )}
    </div>
  )
}
