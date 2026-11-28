// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Role selection checkbox list with administrative locking and scrollable container.
 * JA: 管理者保護ロックおよびスクロールコンテナを備えたロール選択チェックボックス一覧。
 */

import { Lock } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { Role } from '@/types'

interface Props {
  allRoles: Role[]
  selectedRoleIds: Set<string>
  onToggleRole: (roleId: string) => void
  loaded: boolean
  /**
   * EN: Whether controls are locked in read-only mode for protected accounts.
   * JA: 保護された管理者アカウント向けに操作不可（参照専用）とするかどうか。
   */
  disabled?: boolean
}

/**
 * EN: Checkbox group allowing assignment of one or more security roles to a user.
 * JA: ユーザーに対して1つ以上のセキュリティロールを割り当てるチェックボックスグループ。
 */
export default function UserRoleSelector({ allRoles, selectedRoleIds, onToggleRole, loaded, disabled = false }: Props) {
  const { t } = useI18n()

  if (!loaded) return <p className="text-xs text-gray-400">{t('common.loading')}</p>
  if (allRoles.length === 0) {
    // 「割り当てるロールがない」旨を新語彙で表示 (旧 roles.no_roles と併用)
    return <p className="text-xs text-gray-400">{t('roles.no_roles')}</p>
  }

  return (
    <div className={`border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[180px] overflow-y-auto space-y-0.5 ${disabled ? 'opacity-60' : ''}`}>
      {allRoles.map(r => (
        <label key={r.id} className={`flex items-center gap-2 py-1 px-2 rounded-lg ${disabled ? 'cursor-not-allowed' : 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/70 cursor-pointer'}`}>
          <input
            type="checkbox"
            checked={selectedRoleIds.has(r.id)}
            onChange={() => onToggleRole(r.id)}
            disabled={disabled}
          />
          <span className="text-sm font-bold text-gray-700 dark:text-gray-200 flex-1">{r.name}</span>
          {r.is_system_role && (
            <span title={t('roles.system_role')} className="inline-flex items-center gap-1 text-[10px] font-black px-1.5 py-0.5 rounded bg-yellow-100 text-yellow-700">
              <Lock size={10} /> {t('roles.system_role_short')}
            </span>
          )}
        </label>
      ))}
    </div>
  )
}
