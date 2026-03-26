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

export function formatUptime(seconds: number): string {
  const days  = Math.floor(seconds / 86400)
  const hours = Math.floor((seconds % 86400) / 3600)
  const mins  = Math.floor((seconds % 3600) / 60)
  if (days  > 0) return `${days}日 ${hours}時間`
  if (hours > 0) return `${hours}時間 ${mins}分`
  return `${mins}分`
}

/**
 * ISO 8601 文字列を指定タイムゾーンでフォーマットする。
 * timezone を省略した場合は Asia/Tokyo をデフォルトにする。
 *
 * ※ コンポーネント内では SettingsContext の formatDateTZ() を優先使用してください。
 *   このユーティリティは、Context が使えない箇所（型定義ファイル等）向けです。
 */
export function formatDate(iso: string, timezone: string = 'Asia/Tokyo'): string {
  if (!iso) return ''
  try {
    return new Date(iso).toLocaleString('ja-JP', {
      timeZone: timezone,
      year:   'numeric',
      month:  '2-digit',
      day:    '2-digit',
      hour:   '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    return new Date(iso).toLocaleString('ja-JP')
  }
}

/** 短縮形: MM/DD HH:mm のみ */
export function formatDateShort(iso: string, timezone: string = 'Asia/Tokyo'): string {
  if (!iso) return ''
  try {
    return new Date(iso).toLocaleString('ja-JP', {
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

export const SERVER_TYPE_LABELS: Record<string, string> = {
  vanilla: 'Vanilla',
  paper:   'Paper',
  spigot:  'Spigot',
  forge:   'Forge',
  fabric:  'Fabric',
  bedrock: 'Bedrock',
}

export const SERVER_TYPE_COLORS: Record<string, string> = {
  vanilla: 'bg-green-100 text-green-700',
  paper:   'bg-blue-100 text-blue-700',
  spigot:  'bg-yellow-100 text-yellow-700',
  forge:   'bg-orange-100 text-orange-700',
  fabric:  'bg-purple-100 text-purple-700',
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

/**
 * STATUS_LABELS は i18n 対応のため削除しています。
 * コンポーネント側で useI18n() の t('server.status.{status}') を使用してください。
 *
 * 後方互換のために残す場合はフォールバック用の日本語値を保持します。
 */
export const STATUS_LABELS: Record<string, string> = {
  running:  '稼働中',
  stopped:  '停止中',
  starting: '起動中',
  stopping: '停止処理中',
  crashed:  'クラッシュ',
  lost:     '紛失',
}
