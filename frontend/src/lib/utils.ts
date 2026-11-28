// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Common utility functions including Tailwind class merging, error parsing, and i18n formatters.
 * JA: Tailwindクラス結合、APIエラー解析、および言語コード変換などの共通ユーティリティ。
 */

import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'
// EN: Built-in symmetric JA/EN fallback dictionaries when `t` is omitted outside hooks.
// JA: `t` 未指定時に使用する内蔵 JA/EN 対称フォールバック辞書。
import { BUILTIN_FALLBACK_JA, BUILTIN_FALLBACK_EN, type LangData } from '@/contexts/i18nFallbacks'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatBytes(bytes: number): string {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`
}

export function formatUptime(
  seconds: number,
  t?: (key: string, params?: Record<string, string | number>) => string,
): string {
  const days  = Math.floor(seconds / 86400)
  const hours = Math.floor((seconds % 86400) / 3600)
  const mins  = Math.floor((seconds % 3600) / 60)
  // ハードコードされていた日本語単位 (日/時間/分) を i18n キー化。
  if (t) {
    if (days  > 0) return t('uptime.days_hours',   { d: days, h: hours })
    if (hours > 0) return t('uptime.hours_mins',   { h: hours, m: mins })
    return t('uptime.mins', { m: mins })
  }
  // EN: Resolve localized unit templates via the built-in fallback dictionary when `t` is not provided.
  // JA: `t` 未指定時は内蔵フォールバック辞書の `uptime.*` キーからロケール別に解決する。
  const fb = (key: string, params: Record<string, number>) =>
    builtinLookup(key, params) ?? key
  if (days  > 0) return fb('uptime.days_hours', { d: days, h: hours })
  if (hours > 0) return fb('uptime.hours_mins', { h: hours, m: mins })
  return fb('uptime.mins', { m: mins })
}

/**
 * EN: Resolve localized message from built-in fallback dictionaries outside React hooks.
 * JA: Reactフック外コンテキストから内蔵フォールバック辞書を用いてメッセージを解決する。
 */
function builtinLookup(key: string, params: Record<string, string | number>): string | undefined {
  let isJa = true
  try {
    const stored = typeof localStorage !== 'undefined' ? localStorage.getItem('sector-tail-lang') : null
    isJa = stored
      ? stored.startsWith('ja')
      : (typeof navigator !== 'undefined' ? (navigator.language || 'ja').startsWith('ja') : true)
  } catch { /* noop */ }
  const dict: LangData = isJa ? BUILTIN_FALLBACK_JA : BUILTIN_FALLBACK_EN
  let cur: any = dict
  for (const part of key.split('.')) {
    if (cur == null || typeof cur !== 'object') return undefined
    cur = cur[part]
  }
  if (typeof cur !== 'string') return undefined
  return cur.replace(/\{(\w+)\}/g, (_: string, k: string) =>
    params[k] !== undefined ? String(params[k]) : `{${k}}`)
}

// EN: Resolve browser IANA timezone on client or 'UTC' during SSR as safe fallback.
// JA: クライアント側ではブラウザの IANA タイムゾーンを、SSR 時には安全な 'UTC' を既定値として返す。
export function getDefaultTimezone(): string {
  if (typeof window === 'undefined') return 'UTC'
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
  } catch {
    return 'UTC'
  }
}

// EN: Format an ISO timestamp using the configured or browser timezone and BCP47 locale (`ja-JP` default).
// JA: 指定またはブラウザ既定のタイムゾーンおよび BCP47 ロケール (既定 `ja-JP`) で ISO 日時をフォーマットする。
export function formatDate(iso: string, timezone?: string, locale: string = 'ja-JP'): string {
  if (!iso) return ''
  const effectiveTz = (timezone && timezone.trim()) || getDefaultTimezone()
  try {
    return new Date(iso).toLocaleString(locale, {
      timeZone: effectiveTz,
      year:   'numeric',
      month:  '2-digit',
      day:    '2-digit',
      hour:   '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    try {
      return new Date(iso).toLocaleString(locale, { timeZone: 'UTC' })
    } catch {
      return iso
    }
  }
}

export function formatDateShort(iso: string, timezone?: string, locale: string = 'ja-JP'): string {
  if (!iso) return ''
  const effectiveTz = (timezone && timezone.trim()) || getDefaultTimezone()
  try {
    return new Date(iso).toLocaleString(locale, {
      timeZone: effectiveTz,
      month:  '2-digit',
      day:    '2-digit',
      hour:   '2-digit',
      minute: '2-digit',
    })
  } catch {
    return ''
  }
}

/**
 * EN: Convert internal i18n language code into BCP 47 compliant locale tag.
 * JA: 内部i18n言語コードをBCP 47準拠のロケールタグへ変換する。
 */
export function langToBcp47(lang: string | undefined | null): string {
  if (!lang) return 'ja-JP'
  try {
    const tag = String(lang).replace(/_/g, '-')
    // EN: Validate locale tag syntax using Intl.DateTimeFormat.
    // JA: Intl.DateTimeFormat によりロケールタグ形式の妥当性を検証する。
    new Intl.DateTimeFormat(tag)
    return tag
  } catch {
    return 'ja-JP'
  }
}

type TranslatorFn = (key: string, params?: Record<string, string | number>) => string

/**
 * EN: Error wrapper carrying a pre-localized user-facing API message.
 * JA: 事前ローカライズ済みの API エラーメッセージを保持するエラークラス。
 */
export class LocalizedApiError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'LocalizedApiError'
  }
}

/**
 * EN: Resolve an 'i18n:<key>?param=val' encoded string using client dictionary or built-in fallbacks.
 * JA: 'i18n:<key>?param=val' 形式の文字列をクライアント翻訳辞書または内蔵フォールバック辞書で解決する。
 */
export function translateI18nText(
  raw: string | null | undefined,
  t?: TranslatorFn,
  fallback?: string,
): string {
  if (!raw) return fallback ?? ''
  if (!raw.startsWith('i18n:')) return raw
  const body = raw.slice('i18n:'.length)
  const qIndex = body.indexOf('?')
  const key = qIndex >= 0 ? body.slice(0, qIndex) : body
  const params: Record<string, string | number> = {}
  if (qIndex >= 0) {
    try {
      const sp = new URLSearchParams(body.slice(qIndex + 1))
      sp.forEach((value, name) => {
        params[name] = value
      })
    } catch {
      /* noop */
    }
  }
  if (t) {
    const translated = t(key, params)
    // EN: Guard against missing keys where t() returns the raw key string.
    // JA: 辞書未登録キーがキー名そのまま返されるのを防ぐため一致時はフォールバックへ回す。
    if (translated && translated !== key) return translated
  }
  const builtin = builtinLookup(key, params)
  if (builtin && builtin !== key) return builtin
  return fallback ?? key
}

/**
 * EN: Extract user-facing error message string from Axios or pre-localized API error objects.
 * JA: Axios または事前ローカライズ済み API エラーオブジェクトからユーザー向けメッセージを抽出する。
 */
export function extractErrorMessage(
  e: any,
  fallback: string,
  t?: TranslatorFn,
): string {
  if (e instanceof LocalizedApiError && e.message) {
    return translateI18nText(e.message, t, fallback)
  }
  const detail = e?.response?.data?.detail
  if (Array.isArray(detail)) {
    return detail.map((d: any) => d.msg || JSON.stringify(d)).join(', ')
  }
  if (detail && typeof detail === 'object' && detail.i18n_key) {
    if (t) return `${t(detail.i18n_key, detail.params)} (${detail.code})`
    return `${detail.i18n_key} (${detail.code})`
  }
  if (typeof detail === 'string') {
    if (detail.startsWith('i18n:')) {
      return translateI18nText(detail, t, fallback)
    }
    return detail
  }
  return fallback
}

/**
 * EN: Parse a failed Fetch API response JSON detail into a LocalizedApiError instance.
 * JA: 失敗した Fetch API レスポンスの detail を解析し、ローカライズ済みメッセージを持つ例外を生成する。
 */
export async function extractFetchError(
  res: Response,
  fallback: string,
  t?: TranslatorFn,
): Promise<LocalizedApiError> {
  try {
    const data = await res.json()
    return new LocalizedApiError(extractErrorMessage({ response: { data } }, fallback, t))
  } catch {
    return new LocalizedApiError(fallback)
  }
}

// EN: Server type display names are resolved via `server.type.*` i18n keys (`data/lang/{ja_JP,en_US}.json`).
// JA: サーバー種別の表示名は全画面共通で i18n キー `server.type.*` から解決する。

export const SERVER_TYPE_COLORS: Record<string, string> = {
  vanilla:            'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300',
  paper:              'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
  spigot:             'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/40 dark:text-yellow-300',
  forge:              'bg-orange-100 text-orange-700 dark:bg-orange-900/40 dark:text-orange-300',
  fabric:             'bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300',
  neoforge:           'bg-teal-100 text-teal-700 dark:bg-teal-900/40 dark:text-teal-300',
  bedrock:            'bg-pink-100 text-pink-700 dark:bg-pink-900/40 dark:text-pink-300',
  purpur:             'bg-fuchsia-100 text-fuchsia-700 dark:bg-fuchsia-900/40 dark:text-fuchsia-300',
  folia:              'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300',
  velocity:           'bg-cyan-100 text-cyan-700 dark:bg-cyan-900/40 dark:text-cyan-300',
  bungeecord:         'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
  youer:              'bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300',
  geyser_standalone:  'bg-sky-100 text-sky-700 dark:bg-sky-900/40 dark:text-sky-300',
  bedrock_connect:    'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
  mc_xbox_broadcast:  'bg-lime-100 text-lime-700 dark:bg-lime-900/40 dark:text-lime-300',
  waterdogpe:         'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
  viaproxy:           'bg-violet-100 text-violet-700 dark:bg-violet-900/40 dark:text-violet-300',
}

export const STATUS_COLORS: Record<string, string> = {
  running:  'text-green-500',
  stopped:  'text-gray-400',
  starting: 'text-yellow-500',
  stopping: 'text-orange-500',
  crashed:  'text-red-500',
  lost:     'text-orange-400',
}

