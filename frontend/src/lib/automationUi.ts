// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Automation UI helpers for last-run labels, task summaries, and field layout.
 * JA: 最終実行表示・タスク要約・入力欄レイアウト用のオートメーション UI ヘルパー。
 */

import { I18nContextType } from '@/contexts/I18nContext'
import { describeTaskItem } from '@/lib/automation/describe'
import { resolveTaskType } from '@/lib/automation/taskDefinitions'
import type { AutomationTaskItem, TaskFieldDef } from '@/lib/automation/taskTypes'

type Translator = I18nContextType['t']

export function buildAutomationLastRunLabel(
  t: Translator,
  lastRun: string | null | undefined,
  formatDate: (value: string) => string,
): string {
  return t('automation.last_run_label', {
    date: lastRun ? formatDate(lastRun) : t('automation.never'),
  })
}

const WIDE_TASK_STRING_FIELDS: ReadonlySet<string> = new Set([
  'command',
  'script',
  'working_dir',
  'name_template',
  'url',
  'webhook_url',
  'embed_title',
  'embed_thumbnail_url',
  'embed_image_url',
  'embed_author_icon_url',
  'embed_footer_icon_url',
  'webhook_avatar_url',
])

/**
 * EN: Determine whether a automation task parameter field should occupy one compact grid cell on desktop.
 * JA: デスクトップの 2 カラムグリッドで 1 セル幅に収まるコンパクト項目かを判定する。
 */
export function isCompactAutomationTaskField(field: TaskFieldDef): boolean {
  if (
    field.value_type === 'textarea' ||
    field.value_type === 'embed_fields' ||
    field.value_type === 'headers' ||
    field.value_type === 'weekdays' ||
    field.value_type === 'world_targets'
  ) {
    return false
  }
  if (WIDE_TASK_STRING_FIELDS.has(field.name)) {
    return false
  }
  return true
}

function truncateSummary(raw: unknown, maxLen = 48): string {
  const s = String(raw ?? '').replace(/\s+/g, ' ').trim()
  if (!s) return ''
  return s.length > maxLen ? `${s.slice(0, maxLen - 1)}…` : s
}

function safeEndpointSummary(rawUrl: unknown): string {
  const s = String(rawUrl ?? '').trim()
  if (!s) return ''
  try {
    const u = new URL(s)
    const path = u.pathname && u.pathname !== '/' ? truncateSummary(u.pathname, 24) : ''
    return `${u.hostname}${path}`
  } catch {
    return truncateSummary(s.split('?')[0], 36)
  }
}

/**
 * EN: Build a concise, secret-safe one-line task type label and detail preview for headers and cards.
 * JA: タスクカードのヘッダーや一覧要約向けに、秘匿情報を含まない 1 行の種別ラベルと詳細文字列を生成する。
 */
export function summarizeAutomationTask(
  t: Translator,
  task: Partial<AutomationTaskItem> | null | undefined,
  options?: {
    servers?: Array<{ id?: string; name?: string; display_name?: string }>
    backupProfiles?: Array<{ id?: string; name?: string }>
  },
): { typeLabel: string; detail: string } {
  const resolved = resolveTaskType(task?.task_type)
  if (!resolved) {
    return { typeLabel: t('automation.task_unselected'), detail: '' }
  }
  const labelKey = `automation.task_label.${resolved}`
  const translated = t(labelKey)
  const typeLabel = translated && translated !== labelKey ? translated : resolved
  const params = (task?.params ?? {}) as Record<string, any>
  const customLabel = truncateSummary(task?.label, 32)
  if (customLabel) {
    return { typeLabel, detail: customLabel }
  }

  let detail = ''
  if (resolved === 'command') {
    detail = truncateSummary(params.command, 44)
  } else if (resolved === 'script') {
    detail = truncateSummary(params.script, 40)
  } else if (resolved === 'wait') {
    if (params.mode === 'datetime' && params.run_at) detail = truncateSummary(params.run_at, 24)
    else if (params.time_of_day) detail = String(params.time_of_day)
    else if (Number(params.seconds) > 0) detail = `${Number(params.seconds)}s`
    else {
      const parts: string[] = []
      if (Number(params.relative_days) > 0) parts.push(`${Number(params.relative_days)}d`)
      if (Number(params.relative_hours) > 0) parts.push(`${Number(params.relative_hours)}h`)
      if (Number(params.relative_minutes) > 0) parts.push(`${Number(params.relative_minutes)}m`)
      if (Number(params.relative_seconds) > 0) parts.push(`${Number(params.relative_seconds)}s`)
      detail = parts.join(' ')
    }
  } else if (resolved === 'backup_run_profile') {
    const bp = options?.backupProfiles?.find((b) => b.id === params.profile_id)
    detail = bp?.name ? truncateSummary(bp.name, 36) : ''
  } else if (resolved === 'discord_send') {
    const modeTag = params.mode === 'bot' ? 'Bot' : 'Webhook'
    const textHint = truncateSummary(params.embed_title || params.content, 30)
    detail = textHint ? `${modeTag} · ${textHint}` : modeTag
  } else if (resolved === 'notify') {
    detail = truncateSummary(params.title || params.body, 40)
  } else if (resolved === 'webhook' || resolved === 'http_request') {
    const method = String(params.method || 'POST').toUpperCase()
    const host = safeEndpointSummary(params.url)
    detail = host ? `${method} ${host}` : method
  } else if (resolved === 'clone_server') {
    detail = truncateSummary(params.name_template, 36)
  } else if (resolved === 'world_reset') {
    detail = describeTaskItem(t, { task_type: resolved, params })
  } else if (resolved.startsWith('server_') && (task?.server_id || params.server_id)) {
    const sid = task?.server_id || params.server_id
    const srv = options?.servers?.find((s) => s.id === sid)
    detail = srv ? truncateSummary(srv.display_name || srv.name, 32) : ''
  }

  return { typeLabel, detail }
}
