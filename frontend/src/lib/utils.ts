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

export function extractErrorMessage(e: any, fallback: string): string {
  const detail = e?.response?.data?.detail
  if (Array.isArray(detail)) {
    return detail.map((d: any) => d.msg || JSON.stringify(d)).join(', ')
  }
  if (typeof detail === 'string') {
    return detail
  }
  return fallback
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

export const STATUS_LABELS: Record<string, string> = {
  running:  '稼働中',
  stopped:  '停止中',
  starting: '起動中',
  stopping: '停止処理中',
  crashed:  'クラッシュ',
  lost:     '紛失',
}
