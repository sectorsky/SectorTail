'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Single automation task parameter row dispatcher with tooltip labels, inline variable insertion, and Discord channel helper.
 * JA: ツールチップ・インライン変数挿入ボタン・Discord チャンネル補助表示を備えた単一オートメーションタスク入力行。
 */

import { useRef } from 'react'

import DiscordPlaceholderInsertButton from '@/components/discord/DiscordPlaceholderInsertButton'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import {
  DISCORD_INSERTABLE_FIELD_KEYS,
  insertTextAtCaret,
  isDiscordUrlFieldKey,
} from '@/lib/discordHelpers'
import { isDisabledWhenSatisfied } from '@/lib/automation/taskDefinitions'
import type {
  DiscordCredentialSetSafe,
  AutomationProfileLite,
  AutomationTaskItem,
  TaskFieldDef,
} from '@/lib/automation/taskTypes'

import {
  BackupProfileSelectInput,
  BoolInput,
  ColorInput,
  DateTimeInput,
  DiscordCredentialSelectInput,
  EmbedFieldsInput,
  EnumInput,
  HeadersInput,
  IntInput,
  AutomationProfileSelectInput,
  SecretInput,
  ServerSelectInput,
  StringInput,
  TextareaInput,
  TimeInput,
  WeekdaysInput,
} from './TaskFieldInputs'
import type { WorldResetTargetsState } from './useWorldResetTargets'
import WorldTargetsInput from './WorldTargetsInput'

export interface ChannelIdHelper {
  mode: 'inherited' | 'manual' | 'missing' | 'na'
  message: string | null
  inheritedChannelId?: string
}

export function computeChannelIdHelper(
  task: AutomationTaskItem,
  credentials: DiscordCredentialSetSafe[],
  t: (k: string, p?: any) => string,
): ChannelIdHelper {
  const params = task.params || {}
  if (task.task_type !== 'discord_send') return { mode: 'na', message: null }
  if ((params.mode || 'webhook') !== 'bot') return { mode: 'na', message: null }
  const credId = String(params.bot_credential_id || '')
  if (!credId) {
    return {
      mode: 'manual',
      message: t('automation.discord_channel_helper.no_credential_selected'),
    }
  }
  const cred = (credentials || []).find((c) => c.id === credId && c.kind === 'bot')
  if (!cred) {
    return {
      mode: 'manual',
      message: t('automation.discord_channel_helper.credential_not_found'),
    }
  }
  if (cred.has_default_channel_id) {
    return {
      mode: 'inherited',
      inheritedChannelId: cred.default_channel_id,
      message: t('automation.discord_channel_helper.inherited_from_credential', {
        channel_id: cred.default_channel_id,
      }),
    }
  }
  return {
    mode: 'manual',
    message: t('automation.discord_channel_helper.requires_manual_input'),
  }
}

interface Props {
  field: TaskFieldDef
  task: AutomationTaskItem
  servers: any[]
  backupProfiles: any[]
  credentials: DiscordCredentialSetSafe[]
  automationProfiles: AutomationProfileLite[]
  channelIdHelper: ChannelIdHelper
  worldTargets?: WorldResetTargetsState
  onParamChange: (key: string, value: any) => void
  onServerIdChange: (value: string) => void
}

export default function TaskFieldRow({
  field,
  task,
  servers,
  backupProfiles,
  credentials,
  automationProfiles,
  channelIdHelper,
  worldTargets,
  onParamChange,
  onServerIdChange,
}: Props) {
  const { t } = useI18n()
  const fieldInputRef = useRef<HTMLInputElement | HTMLTextAreaElement | null>(null)
  const label = t(field.label_key)
  const tip = t(field.tooltip_key)
  const example = t(`${field.tooltip_key}_example`)
  const value =
    field.name === 'server_id'
      ? task.server_id ?? ''
      : task.params?.[field.name] ?? ''

  const disabled = isDisabledWhenSatisfied(field.disabled_when, task.params || {})
  const kindFilter = (field.meta && field.meta.credential_kind) as 'webhook' | 'bot' | undefined
  const isDiscordSend = task.task_type === 'discord_send'
  const showInsertVar =
    isDiscordSend &&
    !field.secret &&
    DISCORD_INSERTABLE_FIELD_KEYS.has(field.name) &&
    (field.value_type === 'string' || field.value_type === 'textarea')

  const handleInsertToken = (token: string) => {
    const el = fieldInputRef.current
    const { nextValue, nextCursor } = insertTextAtCaret(el, String(value ?? ''), token)
    onParamChange(field.name, nextValue)
    if (el && typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
      window.requestAnimationFrame(() => {
        try {
          el.focus()
          if (typeof el.setSelectionRange === 'function') el.setSelectionRange(nextCursor, nextCursor)
        } catch {
          // EN: Ignore focus errors on unmounted inputs.
          // JA: アンマウント済み要素へのフォーカス例外は無視する。
        }
      })
    }
  }

  let input: React.ReactNode
  switch (field.value_type) {
    case 'server':
      input = <ServerSelectInput value={value || ''} servers={servers} onChange={onServerIdChange} disabled={disabled} />
      break
    case 'backup_profile':
      input = <BackupProfileSelectInput value={value || ''} backupProfiles={backupProfiles} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'discord_credential':
      input = <DiscordCredentialSelectInput value={value || ''} credentials={credentials} kindFilter={kindFilter} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'automation_profile':
      input = <AutomationProfileSelectInput value={value || ''} profiles={automationProfiles} servers={servers} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'embed_fields':
      input = (
        <EmbedFieldsInput
          field={field}
          value={value}
          onChange={(v) => onParamChange(field.name, v)}
          disabled={disabled}
          enableDiscordPlaceholders={isDiscordSend}
        />
      )
      break
    case 'color':
      input = <ColorInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'enum':
      input = <EnumInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'bool':
      input = <BoolInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'int':
      input = <IntInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'textarea':
      input = (
        <TextareaInput
          field={field}
          value={value}
          onChange={(v) => onParamChange(field.name, v)}
          disabled={disabled}
          inputRef={(el) => { fieldInputRef.current = el }}
        />
      )
      break
    case 'secret':
      input = <SecretInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'datetime':
      input = <DateTimeInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'time':
      input = <TimeInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'weekdays':
      input = <WeekdaysInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'world_targets':
      input = <WorldTargetsInput value={value} info={worldTargets ?? null} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    case 'headers':
      input = <HeadersInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      break
    default:
      input = field.secret ? (
        <SecretInput field={field} value={value} onChange={(v) => onParamChange(field.name, v)} disabled={disabled} />
      ) : (
        <StringInput
          field={field}
          value={value}
          onChange={(v) => onParamChange(field.name, v)}
          disabled={disabled}
          inputRef={(el) => { fieldInputRef.current = el }}
        />
      )
  }

  const showChannelHelper =
    isDiscordSend && field.name === 'channel_id' && channelIdHelper.message

  return (
    <div className="min-w-0">
      <div className="mb-1 flex items-center justify-between gap-2">
        <label className="flex min-w-0 items-center gap-1 text-[11px] font-bold text-gray-500 dark:text-gray-300">
          <span className="truncate">
            {label}
            {field.required ? ' *' : ''}
          </span>
          {tip && tip !== field.tooltip_key && (
            <Tooltip
              text={tip}
              example={example && example !== `${field.tooltip_key}_example` ? example : undefined}
            />
          )}
        </label>
        {showInsertVar && (
          <DiscordPlaceholderInsertButton
            context="automation"
            isUrlField={isDiscordUrlFieldKey(field.name)}
            fieldLabel={label}
            disabled={disabled}
            onInsert={handleInsertToken}
          />
        )}
      </div>
      {input}
      {showChannelHelper && (
        <p
          className={`mt-1 rounded-2xl px-3 py-1.5 text-[10.5px] ${
            channelIdHelper.mode === 'inherited'
              ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-200'
              : 'bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-200'
          }`}
        >
          {channelIdHelper.message}
        </p>
      )}
    </div>
  )
}
