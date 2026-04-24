'use client'
/**
 * 保存先の認証状態バッジ。
 *
 * 状態の可視化と、期限切れ/エラー時の UI フィードバックを提供する。
 *
 * 修正: ラベル文言とアイコンを拡充し、
 *       「未設定 (認証/接続が必要)」「設定済み (未認証)」「認証済み ✅」
 *       「認証済み（期限切れ） ⚠️」「エラー発生 ❌」をカバーするように更新。
 *       `variant` ("chip" | "inline") と `hint` をサポートし、
 *       フォーム下部にも収まる「ラベル + 補足テキスト」の一体表示を可能にする。
 */
import { CheckCircle, Circle, AlertTriangle, XCircle, Clock } from 'lucide-react'
import { BackupDestinationAuthState } from '@/types'

type Entry = {
  /** バッジの短い表示名 */
  label: string
  /** フォーム下部で使う、もう少し説明的な表示 */
  longLabel: string
  /** 本文色 + 背景色 (Tailwind) */
  color: string
  /** アイコン */
  Icon: any
  /** ラベル末尾の絵文字 (仕様で明示されているもの) */
  emoji?: string
}

const STATE_MAP: Record<BackupDestinationAuthState, Entry> = {
  not_configured: {
    label: '未設定',
    longLabel: '未設定 (認証/接続が必要)',
    color: 'text-gray-500 bg-gray-100 dark:bg-gray-800',
    Icon: Circle,
  },
  configured: {
    label: '設定済み (未認証)',
    longLabel: '設定済み (未認証)',
    color: 'text-blue-600 bg-blue-50 dark:bg-blue-500/10',
    Icon: Circle,
  },
  authenticated: {
    label: '認証済み',
    longLabel: '認証済み',
    color: 'text-green-600 bg-emerald-50 dark:bg-emerald-500/10',
    Icon: CheckCircle,
    emoji: '✅',
  },
  expired: {
    label: '認証済み（期限切れ）',
    longLabel: '認証済み（期限切れ）',
    color: 'text-yellow-600 bg-amber-50 dark:bg-amber-500/10',
    Icon: Clock,
    emoji: '⚠️',
  },
  error: {
    label: 'エラー発生',
    longLabel: 'エラー発生',
    color: 'text-red-600 bg-red-50 dark:bg-red-500/10',
    Icon: XCircle,
    emoji: '❌',
  },
}

export default function AuthStateBadge({
  state,
  variant = 'chip',
  hint,
}: {
  state: BackupDestinationAuthState | undefined
  /** 'chip'=丸い小バッジ / 'inline'=フォーム下部のフル幅ラベル */
  variant?: 'chip' | 'inline'
  /** inline バリアント時に右側に表示する補足テキスト */
  hint?: string
}) {
  const entry = STATE_MAP[state ?? 'not_configured'] ?? STATE_MAP.not_configured
  const { Icon, emoji } = entry
  if (variant === 'inline') {
    return (
      <div
        className={`flex flex-wrap items-center gap-2 rounded-2xl border border-transparent px-3 py-2 text-xs font-bold ${entry.color}`}
      >
        <Icon size={14} />
        <span>
          {entry.longLabel}
          {emoji ? ` ${emoji}` : ''}
        </span>
        {hint ? (
          <span className="ml-auto text-[11px] font-semibold opacity-80">
            {hint}
          </span>
        ) : null}
      </div>
    )
  }
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-black ${entry.color}`}
    >
      <Icon size={12} />
      {entry.label}
      {emoji ? ` ${emoji}` : ''}
    </span>
  )
}

export function ConnectionResultBadge({
  status,
  message,
}: {
  status?: string
  message?: string
}) {
  if (!status || status === 'unknown') return null
  const success = status === 'success'
  const Icon = success ? CheckCircle : AlertTriangle
  const klass = success
    ? 'text-green-600 bg-emerald-50 dark:bg-emerald-500/10'
    : 'text-red-600 bg-red-50 dark:bg-red-500/10'
  return (
    <span
      title={message}
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-black ${klass}`}
    >
      <Icon size={12} />
      {success ? '接続 OK' : '接続失敗'}
    </span>
  )
}
