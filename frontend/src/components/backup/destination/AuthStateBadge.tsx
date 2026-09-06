'use client'
/**
 * 保存先の認証状態バッジ。
 *
 * 状態の可視化と、期限切れ/エラー時の UI フィードバックを提供する。
 *
 * 修正:
 *   (1) ラベル文字列を i18n キー (`googleDrive.auth.*`) で描画する。
 *       en / ja 両対応とし、言語切替にそのまま追随できる。
 *   (2) `variant` ("chip" | "inline") と `hint` をサポート。
 *       フォーム下部にも収まる「ラベル + 補足テキスト」の一体表示を可能にする。
 *   (3) 絵文字 (✅/⚠️/❌) は翻訳ファイル側に含めて、
 *       ここでは追加で結合しないようにする (二重表示防止)。
 */
import { CheckCircle, Circle, AlertTriangle, XCircle, Clock } from 'lucide-react'
import { BackupDestinationAuthState } from '@/types'
import { useI18n } from '@/contexts/I18nContext'

type Entry = {
  /** バッジの短い表示キー (i18n) */
  labelKey: string
  /** 本文色 + 背景色 (Tailwind) */
  color: string
  /** アイコン */
  Icon: any
}

// 修正: ラベルは googleDrive.auth.* の翻訳キーを参照。
//       Google Drive 以外の OAuth 保存先でも同じ文言セットを流用するため、
//       namespace は `googleDrive` を共通表示ラベルとして利用している。
const STATE_MAP: Record<BackupDestinationAuthState, Entry> = {
  not_configured: {
    labelKey: 'googleDrive.auth.notConfigured',
    color: 'text-gray-500 bg-gray-100 dark:bg-gray-800',
    Icon: Circle,
  },
  configured: {
    labelKey: 'googleDrive.auth.configured',
    color: 'text-blue-600 bg-blue-50 dark:bg-blue-500/10',
    Icon: Circle,
  },
  authenticated: {
    labelKey: 'googleDrive.auth.authenticated',
    color: 'text-green-600 bg-emerald-50 dark:bg-emerald-500/10',
    Icon: CheckCircle,
  },
  expired: {
    labelKey: 'googleDrive.auth.expired',
    color: 'text-yellow-600 bg-amber-50 dark:bg-amber-500/10',
    Icon: Clock,
  },
  error: {
    labelKey: 'googleDrive.auth.error',
    color: 'text-red-600 bg-red-50 dark:bg-red-500/10',
    Icon: XCircle,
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
  /** inline バリアント時に右側に表示する補足テキスト (すでに翻訳済み文字列) */
  hint?: string
}) {
  const { t } = useI18n()
  const entry = STATE_MAP[state ?? 'not_configured'] ?? STATE_MAP.not_configured
  const { Icon } = entry
  const label = t(entry.labelKey)
  if (variant === 'inline') {
    return (
      <div
        className={`flex flex-wrap items-center gap-2 rounded-2xl border border-transparent px-3 py-2 text-xs font-bold ${entry.color}`}
      >
        <Icon size={14} />
        <span>{label}</span>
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
      {label}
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
  const { t } = useI18n()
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
      {success ? t('backup.destination.connectOkShort') : t('backup.destination.connectFailShort')}
    </span>
  )
}
