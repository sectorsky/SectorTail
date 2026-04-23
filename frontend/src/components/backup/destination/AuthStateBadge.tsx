'use client'
/**
 * 保存先の認証状態バッジ。
 *
 * 状態の可視化と、期限切れ/エラー時の UI フィードバックを提供する。
 */
import { CheckCircle, Circle, AlertTriangle, XCircle, Clock } from 'lucide-react'
import { BackupDestinationAuthState } from '@/types'

const STATE_MAP: Record<BackupDestinationAuthState, { label: string; color: string; Icon: any }> = {
  not_configured: { label: '未設定',   color: 'text-gray-400 bg-gray-100 dark:bg-gray-800',   Icon: Circle },
  configured:     { label: '設定済み', color: 'text-blue-500 bg-blue-50 dark:bg-blue-500/10',  Icon: Circle },
  authenticated:  { label: '認証済み', color: 'text-emerald-500 bg-emerald-50 dark:bg-emerald-500/10', Icon: CheckCircle },
  expired:        { label: '期限切れ', color: 'text-amber-500 bg-amber-50 dark:bg-amber-500/10', Icon: Clock },
  error:          { label: 'エラー',   color: 'text-red-500 bg-red-50 dark:bg-red-500/10', Icon: XCircle },
}

export default function AuthStateBadge({ state }: { state: BackupDestinationAuthState | undefined }) {
  const entry = STATE_MAP[state ?? 'not_configured'] ?? STATE_MAP.not_configured
  const { Icon } = entry
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-black ${entry.color}`}>
      <Icon size={12} />
      {entry.label}
    </span>
  )
}

export function ConnectionResultBadge({ status, message }: { status?: string; message?: string }) {
  if (!status || status === 'unknown') return null
  const success = status === 'success'
  const Icon = success ? CheckCircle : AlertTriangle
  const klass = success
    ? 'text-emerald-600 bg-emerald-50 dark:bg-emerald-500/10'
    : 'text-red-500 bg-red-50 dark:bg-red-500/10'
  return (
    <span title={message} className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-black ${klass}`}>
      <Icon size={12} />
      {success ? '接続 OK' : '接続失敗'}
    </span>
  )
}
