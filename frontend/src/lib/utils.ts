import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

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
  // t が渡されない既存呼び出しに備えて日本語既定値をフォールバックとして残す。
  if (t) {
    if (days  > 0) return t('uptime.days_hours',   { d: days, h: hours })
    if (hours > 0) return t('uptime.hours_mins',   { h: hours, m: mins })
    return t('uptime.mins', { m: mins })
  }
  if (days  > 0) return `${days}日 ${hours}時間`
  if (hours > 0) return `${hours}時間 ${mins}分`
  return `${mins}分`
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
export function extractErrorMessage(
  e: any,
  fallback: string,
  t?: (key: string, params?: Record<string, string | number>) => string,
): string {
  const detail = e?.response?.data?.detail
  if (Array.isArray(detail)) {
    return detail.map((d: any) => d.msg || JSON.stringify(d)).join(', ')
  }
  if (typeof detail === 'string') {
    if (detail.startsWith('i18n:') && t) {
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
      const translated = t(key, params)
      // キーが未定義の場合 t() はキー文字列をそのまま返す → fallback に倒す
      return translated !== key ? translated : fallback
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
  vanilla: 'bg-green-100 text-green-700',
  paper:   'bg-blue-100 text-blue-700',
  spigot:  'bg-yellow-100 text-yellow-700',
  forge:   'bg-orange-100 text-orange-700',
  fabric:  'bg-purple-100 text-purple-700',
  neoforge: 'bg-teal-100 text-teal-700',
  bedrock: 'bg-pink-100 text-pink-700',
}

export const STATUS_COLORS: Record<string, string> = {
  running:  'text-green-500',
  stopped:  'text-gray-400',
  starting: 'text-yellow-500',
  stopping: 'text-orange-500',
  crashed:  'text-red-500',
  lost:     'text-orange-400',
}

// [改修①/i18n] ステータス表示は翻訳キー `server.status.*` を使うこと
// (data/lang/ja_JP.json / en_US.json に定義済み)。
// 本定数は互換維持のため残すが、新規コードでは t('server.status.<name>') を使う。
export const STATUS_LABELS: Record<string, string> = {
  running:  '稼働中',
  stopped:  '停止中',
  starting: '起動中',
  stopping: '停止処理中',
  crashed:  'クラッシュ',
  lost:     '紛失',
}
// ※上記 STATUS_LABELS は後方互換のためにのみ残置。新規コードでは必ず
//   t('server.status.<name>') を使用すること (ja/en 両対応)。
