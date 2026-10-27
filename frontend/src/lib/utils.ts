import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'
// [F-206] t 未指定時のフォールバック解決用 (日本語ハードコード廃止)。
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
  // [改修①/i18n] ハードコードされていた日本語単位 (日/時間/分) を i18n キー化。
  if (t) {
    if (days  > 0) return t('uptime.days_hours',   { d: days, h: hours })
    if (hours > 0) return t('uptime.hours_mins',   { h: hours, m: mins })
    return t('uptime.mins', { m: mins })
  }
  // [F-206] t 未渡し時の日本語ハードコード (「○日○時間」等) を廃止し、
  // 内蔵フォールバック辞書 (i18nFallbacks の uptime.* キー、ja/en 対称) から
  // localStorage / ブラウザ言語に応じて解決する。
  const fb = (key: string, params: Record<string, number>) =>
    builtinLookup(key, params) ?? key
  if (days  > 0) return fb('uptime.days_hours', { d: days, h: hours })
  if (hours > 0) return fb('uptime.hours_mins', { h: hours, m: mins })
  return fb('uptime.mins', { m: mins })
}

/** [F-206] 内蔵フォールバック辞書からキーを解決する (フック外・t 未指定用)。 */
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

// [改修 i18n] 'ja-JP' ハードコードを廃止。
// 呼び出し側 (I18nContext の lang) から BCP47 ロケールを受け取れるよう
// オプション引数 locale を追加した (省略時は従来挙動 'ja-JP' を維持し後方互換を確保)。
export function formatDate(iso: string, timezone: string = 'Asia/Tokyo', locale: string = 'ja-JP'): string {
  if (!iso) return ''
  try {
    return new Date(iso).toLocaleString(locale, {
      timeZone: timezone,
      year:   'numeric',
      month:  '2-digit',
      day:    '2-digit',
      hour:   '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    return new Date(iso).toLocaleString(locale)
  }
}

export function formatDateShort(iso: string, timezone: string = 'Asia/Tokyo', locale: string = 'ja-JP'): string {
  if (!iso) return ''
  try {
    return new Date(iso).toLocaleString(locale, {
      timeZone: timezone,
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
 * API エラーレスポンスからユーザー向けメッセージを抽出する。
 *
 * [改修①/i18n] バックエンドが返す `i18n:<key>?param=value&...` 形式の
 * detail を検出し、第 3 引数で渡された `t()` で現在の表示言語 (ja_JP/en_US)
 * に翻訳して返す。NotificationCenter / RestoreModal 等で既に使われている
 * 通知向け i18n キー方式と同じ仕組みを API エラーにも適用する。
 *
 * t を渡さない既存呼び出しでは従来通り detail 文字列をそのまま返すので、
 * 後方互換性は完全に維持される。
 */
/**
 * [今回追加] i18n 言語コード (ja_JP / en_US / zh_Hant_TW 等) を
 * Intl / toLocaleString で使用できる BCP 47 タグ (ja-JP / en-US) へ変換する。
 *
 * 従来は各所で `lang.replace('_', '-')` としていたが、これは最初の 1 個しか
 * 置換しないため 3 セグメントのコード (例: zh_Hant_TW) が不正なタグ
 * "zh-Hant_TW" になり、Intl.DateTimeFormat が RangeError を送出して
 * catch 側のフォールバックに落ちる (日時フォーマット連動が働かない) 不具合があった。
 * 本関数はすべての区切りを正規化し、不正値は 'ja-JP' にフォールバックする。
 */
export function langToBcp47(lang: string | undefined | null): string {
  if (!lang) return 'ja-JP'
  try {
    const tag = String(lang).replace(/_/g, '-')
    // 妥当性検証 (不正タグなら RangeError → catch で既定値)
    new Intl.DateTimeFormat(tag)
    return tag
  } catch {
    return 'ja-JP'
  }
}

export function extractErrorMessage(
  e: any,
  fallback: string,
  t?: (key: string, params?: Record<string, string | number>) => string,
): string {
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
      const body = detail.slice('i18n:'.length)
      const qIndex = body.indexOf('?')
      const key = qIndex >= 0 ? body.slice(0, qIndex) : body
      const params: Record<string, string> = {}
      if (qIndex >= 0) {
        for (const pair of body.slice(qIndex + 1).split('&')) {
          if (!pair) continue
          const eq = pair.indexOf('=')
          if (eq > 0) {
            params[decodeURIComponent(pair.slice(0, eq))] =
              decodeURIComponent(pair.slice(eq + 1))
          }
        }
      }
      if (t) {
        const translated = t(key, params)
        // キーが未定義の場合 t() はキー文字列をそのまま返す → fallback に倒す
        return translated !== key ? translated : fallback
      }
      // [TSK-04] t 未指定時の堅牢化: i18n: キーを素通りさせず、
      // 内蔵フォールバック辞書 (i18nFallbacks) での翻訳を試み、
      // 解決できない場合のみ fallback を返す (キー生表示を構造的に防ぐ)。
      const builtin = builtinLookup(key, params)
      if (builtin && builtin !== key) return builtin
      return fallback
    }
    return detail
  }
  return fallback
}

// [改修②-種別名/i18n] ハードコードされていた英語固定の SERVER_TYPE_LABELS を廃止した。
// サーバー種別の表示名は i18n キー `server.type.*` (data/lang/ja_JP.json / en_US.json)
// から取得する方式に統一し、一覧画面・詳細画面・作成/インポートモーダルの
// すべてで同じラベル (ja: バニラ / en: Vanilla 等) が表示されるようにした。
// 互換のため参照が残っていた場合に備えて検索済み: 現在どの画面からも参照されていない。

export const SERVER_TYPE_COLORS: Record<string, string> = {
  vanilla:    'bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300',
  paper:      'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
  spigot:     'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/40 dark:text-yellow-300',
  forge:      'bg-orange-100 text-orange-700 dark:bg-orange-900/40 dark:text-orange-300',
  fabric:     'bg-purple-100 text-purple-700 dark:bg-purple-900/40 dark:text-purple-300',
  neoforge:   'bg-teal-100 text-teal-700 dark:bg-teal-900/40 dark:text-teal-300',
  bedrock:    'bg-pink-100 text-pink-700 dark:bg-pink-900/40 dark:text-pink-300',
  purpur:     'bg-fuchsia-100 text-fuchsia-700 dark:bg-fuchsia-900/40 dark:text-fuchsia-300',
  folia:      'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300',
  velocity:   'bg-cyan-100 text-cyan-700 dark:bg-cyan-900/40 dark:text-cyan-300',
  bungeecord: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
  youer:      'bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300',
}

export const STATUS_COLORS: Record<string, string> = {
  running:  'text-green-500',
  stopped:  'text-gray-400',
  starting: 'text-yellow-500',
  stopping: 'text-orange-500',
  crashed:  'text-red-500',
  lost:     'text-orange-400',
}

// [第6回削除: 指示10] ハードコードされた日本語の STATUS_LABELS を削除。
// ステータス表示は翻訳キー t('server.status.<name>') (data/lang/ja_JP.json /
// en_US.json に定義済み) を使うこと。本定数は未使用のデッドコードであり、
// 削除しても呼び出し側への影響はない (tsc --noEmit で検証済み)。
