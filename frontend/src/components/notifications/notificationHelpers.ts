// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shared notification item types, detail JSON parsers, ETA formatting, and i18n message token resolution helpers.
 * JA: 通知アイテム型定義、detail JSON 解析、ETA 整形、および i18n トークン解決のための共通ヘルパー。
 */

import { translateI18nText, translateKeySafe } from '@/lib/utils'

export interface NotificationItem {
  id: string
  type: string
  status: 'running' | 'success' | 'failed' | 'cancelling' | 'cancelled'
  title: string
  message: string
  detail: string
  group_id: string
  progress: number
  created_at: string
  user_id?: string | null
  server_id?: string | null
  is_read?: boolean
}

export interface SubProgressShape {
  sub_progress?: number
  sub_label_key?: string
  sub_label_params?: Record<string, string | number>
  sub_eta_seconds?: number
  task_index?: number
  task_total?: number
}

const LEGACY_OTHER_LABELS = new Set(['その他', 'Other', 'Otros', '其他', '기타'])

export function parseNotificationDetail(raw: string): { sub: SubProgressShape; rest: Record<string, any> } {
  if (!raw || raw === '{}') return { sub: {}, rest: {} }
  try {
    const data = JSON.parse(raw)
    if (typeof data !== 'object' || data === null) return { sub: {}, rest: {} }
    const sub: SubProgressShape = {}
    const rest: Record<string, any> = {}
    for (const k of Object.keys(data)) {
      if (
        k === 'sub_progress' ||
        k === 'sub_label_key' ||
        k === 'sub_label_params' ||
        k === 'sub_eta_seconds' ||
        k === 'task_index' ||
        k === 'task_total'
      ) {
        ;(sub as Record<string, any>)[k] = data[k]
      } else {
        rest[k] = data[k]
      }
    }
    return { sub, rest }
  } catch {
    return { sub: {}, rest: {} }
  }
}

export function formatNotificationEta(
  seconds: number | undefined,
  t: (k: string, p?: any) => string,
): string {
  if (seconds == null || !Number.isFinite(seconds)) return ''
  const s = Math.max(0, Math.floor(seconds))
  if (s <= 0) return t('notifications.eta_zero')
  if (s < 60) return t('notifications.eta_seconds', { seconds: s })
  const m = Math.floor(s / 60)
  const rs = s % 60
  if (m < 60) return t('notifications.eta_minutes', { minutes: m, seconds: rs })
  const h = Math.floor(m / 60)
  const rm = m % 60
  return t('notifications.eta_hours', { hours: h, minutes: rm })
}

export function resolveNotificationText(
  raw: string,
  t: (k: string, p?: any) => string,
): string {
  if (!raw) return ''
  if (!raw.startsWith('i18n:')) return raw
  const body = raw.slice('i18n:'.length)
  const qIndex = body.indexOf('?')
  const key = qIndex >= 0 ? body.slice(0, qIndex) : body
  const params: Record<string, string | number> = {}
  if (qIndex >= 0) {
    try {
      const sp = new URLSearchParams(body.slice(qIndex + 1))
      sp.forEach((value, name) => {
        // EN: A reason carries its own translation key so that the cause is shown in the viewer's language.
        // JA: reason には翻訳キーが入る。原因も閲覧者の言語で表示するため、ここで解決する。
        params[name] = name === 'reason' && value.startsWith('i18n:') ? resolveNotificationText(value, t) : value
      })
    } catch {
      /* noop */
    }
  }
  const isOther = (v: unknown) => v === '__other__' || LEGACY_OTHER_LABELS.has(String(v ?? ''))
  if (isOther(params.profile_key) || isOther(params.profile)) {
    params.profile = t('backup.other_profile')
  }
  const translated = t(key, params)
  if (translated && translated !== key) return translated
  const encodedParams = new URLSearchParams(params as Record<string, string>).toString()
  return translateI18nText(encodedParams ? `i18n:${key}?${encodedParams}` : `i18n:${key}`, t, key)
}

export function resolveApiErrorDetail(
  raw: any,
  fallbackKey: string,
  t: (k: string, p?: any) => string,
): string {
  const fallbackText = t(fallbackKey)
  if (raw == null) return fallbackText
  if (typeof raw === 'object' && raw.i18n_key) {
    return translateKeySafe(t, String(raw.i18n_key), fallbackText, raw.params)
  }
  let s = ''
  if (typeof raw === 'string') s = raw
  else if (typeof raw === 'object' && typeof raw.detail === 'string') s = raw.detail
  else {
    try {
      s = JSON.stringify(raw)
    } catch {
      s = String(raw)
    }
  }
  if (s.startsWith('i18n:')) return translateI18nText(s, t, fallbackText)
  return s || fallbackText
}

/**
 * EN: Notification types representing instantaneous events rather than determinate progress tasks.
 * JA: 進捗バーを持たないイベント系通知種別の集合。
 */
export const EVENT_NOTIFICATION_TYPES = new Set([
  'alert',
  'server_crash',
  'world_reset',
  'automation_confirmation',
  'automation_skipped',
])

/**
 * EN: Return whether a notification represents a non-progress event card.
 * JA: 対象通知が進捗バーを非表示にすべきイベント通知かどうかを返す。
 */
export function isEventNotification(notif: Pick<NotificationItem, 'type' | 'status'>): boolean {
  return EVENT_NOTIFICATION_TYPES.has(notif.type) && notif.status !== 'running' && notif.status !== 'cancelling'
}

/**
 * EN: Compute Tailwind border/background tone classes for a notification card from type, alert severity, and status.
 * JA: 通知種別・アラート重要度・ステータスから通知カードの配色クラスを算出する。
 */
export function getNotificationStatusTone(
  notif: Pick<NotificationItem, 'type' | 'status'>,
  rest: Record<string, any>,
): string {
  const severity = typeof rest.severity === 'string' ? rest.severity : ''
  const alertKind = typeof rest.kind === 'string' ? rest.kind : ''
  if (notif.type === 'alert') {
    if (alertKind === 'resolve') {
      return 'border-green-200 bg-green-50 dark:border-green-900/30 dark:bg-green-900/10'
    }
    if (severity === 'critical') {
      return 'border-red-200 bg-red-50 dark:border-red-900/30 dark:bg-red-900/10'
    }
    if (severity === 'info') {
      return 'border-pastel-blue/30 bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg'
    }
    return 'border-amber-200 bg-amber-50 dark:border-amber-900/30 dark:bg-amber-900/10'
  }
  if (notif.type === 'server_crash' || notif.status === 'failed') {
    return 'border-red-200 bg-red-50 dark:border-red-900/30 dark:bg-red-900/10'
  }
  if (notif.type === 'automation_skipped' || notif.status === 'cancelling') {
    return 'border-amber-200 bg-amber-50 dark:border-amber-900/30 dark:bg-amber-900/10'
  }
  if (notif.status === 'success') {
    return 'border-green-200 bg-green-50 dark:border-green-900/30 dark:bg-green-900/10'
  }
  if (notif.status === 'cancelled') {
    return 'border-gray-200 bg-gray-50 dark:border-gray-700/30 dark:bg-gray-700/20'
  }
  return 'border-pastel-blue/20 bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg'
}
