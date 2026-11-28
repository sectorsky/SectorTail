'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Visual badge indicating the authentication and token expiry state of remote storage destinations.
 * JA: リモート保存先ターゲットの認証およびトークン有効期限状態を表示するバッジコンポーネント。
 */
import { CheckCircle, Circle, AlertTriangle, XCircle, Clock } from 'lucide-react'
import { BackupDestinationAuthState } from '@/types'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Auth state visual configuration entry.
 * JA: 認証状態の表示設定エントリ。
 */
type Entry = {
  labelKey: string
  color: string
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
  /**
   * EN: Visual variant ('chip' or 'inline').
   * JA: 表示バリアント（'chip' または 'inline'）。
   */
  variant?: 'chip' | 'inline'
  /**
   * EN: Optional auxiliary hint text rendered alongside the badge.
   * JA: バッジの右側に添えて表示する任意の補足テキスト。
   */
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
