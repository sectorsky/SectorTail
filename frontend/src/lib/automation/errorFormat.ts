// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Format backend automation and Discord task result codes into localized user-facing messages.
 * JA: バックエンドのオートメーションおよび Discord タスク結果コードを多言語化された利用者向け文言へ変換するヘルパー。
 */

import { translateKeySafe } from '@/lib/utils'

export type TranslateFn = (key: string, params?: Record<string, string | number>) => string

/**
 * EN: Extract normalized automation error code and optional detail suffix from a raw task message string.
 * JA: 生のタスク結果メッセージ文字列から正規化済みエラーコードおよび補足メッセージ部分を抽出する。
 */
export function parseTaskErrorCode(rawMessage?: string | null): { code: string; rawDetail: string } {
  const msg = String(rawMessage || '').trim()
  if (!msg) return { code: '', rawDetail: '' }
  if (msg.startsWith('discord_bot:')) {
    const rest = msg.slice('discord_bot:'.length)
    const [subCode, ...extra] = rest.split(':')
    return { code: subCode || rest, rawDetail: extra.join(':').trim() }
  }
  if (msg.startsWith('discord_webhook_blocked:')) {
    return { code: 'discord_webhook_blocked', rawDetail: msg.slice('discord_webhook_blocked:'.length).trim() }
  }
  if (msg.startsWith('discord_webhook_failed:')) {
    return { code: 'discord_webhook_failed', rawDetail: msg.slice('discord_webhook_failed:'.length).trim() }
  }
  if (msg.startsWith('invalid:')) {
    return { code: msg.slice('invalid:'.length).trim(), rawDetail: '' }
  }
  return { code: msg, rawDetail: '' }
}

/**
 * EN: Convert backend task result message and detail metadata into a concise localized explanation.
 * JA: バックエンドのタスク実行結果コードと詳細メタ情報から分かりやすいローカライズ済み失敗理由文字列を生成する。
 */
export function formatAutomationTaskMessage(
  t: TranslateFn,
  rawMessage?: string | null,
  detail?: Record<string, any> | null,
): string {
  const rawStr = String(rawMessage || '').trim()
  if (!rawStr) return ''

  // EN: Translate ratio-prefixed execution summaries such as "0/1 (discord_bot:discord_bot_unauthorized)".
  // JA: "0/1 (discord_bot:discord_bot_unauthorized)" のような件数付きサマリーの内側コードを翻訳整形する。
  const summaryMatch = /^(\d+\/\d+)\s*\((.+)\)$/.exec(rawStr)
  if (summaryMatch) {
    const inner = formatAutomationTaskMessage(t, summaryMatch[2], detail)
    return inner ? `${summaryMatch[1]} — ${inner}` : summaryMatch[1]
  }

  const { code, rawDetail } = parseTaskErrorCode(rawStr)
  if (!code) return ''

  let localized = translateKeySafe(t, `automation.task_error.${code}`, '')
  if (!localized) {
    if (code.startsWith('discord_webhook_') && detail?.status_code) {
      localized = translateKeySafe(
        t,
        'automation.task_error.discord_webhook_http',
        `HTTP ${detail.status_code}`,
      )
    } else if (code.startsWith('world_reset_start_')) {
      localized = translateKeySafe(t, `api.world_reset.start.${code.slice('world_reset_start_'.length)}`, code)
    } else if (code.startsWith('world_reset_')) {
      localized = translateKeySafe(t, `api.world_reset.${code.slice('world_reset_'.length)}`, code)
    } else if (code.startsWith('suppressed:')) {
      const reason = code.slice('suppressed:'.length)
      localized = translateKeySafe(t, `automation.suppressed_reason_${reason}`, reason)
    } else {
      localized = rawDetail ? `${code}: ${rawDetail}` : String(rawMessage || code)
    }
  }

  const parts: string[] = [localized]
  if (detail && typeof detail === 'object') {
    const statusCode = detail.status_code
    if (typeof statusCode === 'number' && !localized.includes(String(statusCode))) {
      parts.push(`HTTP ${statusCode}`)
    }
    if (typeof detail.discord_code === 'number') {
      parts.push(`Discord (${detail.discord_code})`)
    }
  }
  return parts.join(' / ')
}

/**
 * EN: Extract the first localized task failure summary from a automation run-now or history response.
 * JA: オートメーション即時実行応答または実行履歴レスポンスから最初のタスク失敗理由を翻訳して抽出する。
 */
export function formatRunOutcomeError(
  t: TranslateFn,
  outcome?: {
    error_message?: string | null
    summary?: string | null
    results?: Array<{ ok?: boolean; message?: string; detail?: Record<string, any> }>
  } | null,
): string {
  if (!outcome) return t('automation.run_now_failed')
  const firstFailed = Array.isArray(outcome.results)
    ? outcome.results.find((r) => r && r.ok === false)
    : undefined
  if (firstFailed?.message) {
    return formatAutomationTaskMessage(t, firstFailed.message, firstFailed.detail || null)
  }
  if (outcome.error_message) {
    return formatAutomationTaskMessage(t, outcome.error_message, null)
  }
  if (outcome.summary) {
    return outcome.summary
  }
  return t('automation.run_now_failed')
}
