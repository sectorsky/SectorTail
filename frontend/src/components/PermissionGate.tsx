'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: UI display gate component conditionally rendering children based on user permissions.
 * JA: ユーザーの保有権限に基づいて子要素の表示を制御するアクセス制御コンポーネント。
 */

import { ReactNode } from 'react'
import { ShieldX } from 'lucide-react'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Props for PermissionGate component.
 * JA: PermissionGate コンポーネントのプロパティ定義。
 */
interface Props {
  /**
   * EN: Required permission key (always displayed if omitted).
   * JA: 表示に必要な権限キー（未指定時は常に表示）。
   */
  permission?: string
  /**
   * EN: When true, restricts access strictly to active administrators.
   * JA: true の場合、有効な管理者 (role === 'admin') のみに表示を限定。
   */
  adminOnly?: boolean
  children: ReactNode
}

/** EN: Tells the visitor that they may not use this page, and whom to ask. JA: この画面を使えないことと、だれに頼めばよいかを伝える。 */
export function PermissionDenied() {
  const { t } = useI18n()
  return (
    <div className="card-puffy flex flex-col items-center justify-center gap-3 px-6 py-16 text-center">
      <ShieldX size={40} aria-hidden="true" className="text-gray-500 dark:text-gray-300" />
      <p className="text-base font-bold text-gray-700 dark:text-gray-100">{t('common.no_permission')}</p>
    </div>
  )
}

/**
 * EN: PermissionGate checks permissions and displays a fallback notice if access is denied.
 * JA: 権限を検証し、拒否された場合はアクセス不可メッセージを代替表示します。
 */
export default function PermissionGate({ permission, adminOnly = false, children }: Props) {
  const { user, isLoading, hasPermission } = useAuth()

  // EN: Permissions are unknown until the account has loaded, so nothing is refused before that.
  // JA: アカウントを読み込むまでは権限が分からないため、その間は拒否の表示を出さない。
  if (isLoading && !user) return <LoadingSpinner className="py-20" />

  const deniedByAdmin = adminOnly && (!user || !user.is_active || user.role !== 'admin')
  const deniedByPermission = Boolean(permission && !hasPermission(permission))

  if (deniedByAdmin || deniedByPermission) {
    return <PermissionDenied />
  }
  return <>{children}</>
}
