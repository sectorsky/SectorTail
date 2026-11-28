'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: User accounts data table with permission-based action buttons and localized timestamps.
 * JA: 権限レベルに基づく操作ボタン制御とローカライズ日時表示を備えたユーザー一覧データテーブル。
 */

import { Pencil, Trash2, Lock, ShieldCheck } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { formatDate, langToBcp47 } from '@/lib/utils'
import { User } from '@/types'

interface Props {
  users: User[]
  onEdit: (u: User) => void
  onDelete: (u: User) => void
  onInspectPermissions?: (u: User) => void
  canUpdate?: boolean
  canDelete?: boolean
}

/**
 * EN: User accounts table rendering account types, roles, and administrative action buttons.
 * JA: アカウント種別、ロール、および管理操作ボタンを表示するユーザーアカウントテーブル。
 */
export default function UserTable({
  users,
  onEdit,
  onDelete,
  onInspectPermissions,
  canUpdate = true,
  canDelete = true,
}: Props) {
  const { t, lang } = useI18n()
  const { user: me } = useAuth()
  const { timezone } = useAppSettings()
  // EN: Convert internal language code to valid BCP-47 locale tag. JA: 内部言語コードを有効な BCP-47 ロケールタグへ変換。
  const locale = langToBcp47(lang)
  const fmt = (iso?: string | null) => (iso ? formatDate(iso, timezone, locale) : '-')

  // EN: Permission-level editing rules: lower values have higher authority; equal/higher levels are locked. JA: 権限レベルに基づく編集制御ルール。
  const SUPERUSER_USERNAME = 'admin'
  const isSuper = (u?: { username?: string; role?: string } | null): boolean =>
    !!u && u.username === SUPERUSER_USERNAME && u.role === 'admin'
  const myRank = me?.role === 'admin' ? 0 : (me?.permission_level ?? 100)
  const canEditTarget = (u: User): boolean => {
    if (u.id === me?.id) return false
    // EN: Super admin accounts cannot be modified by anyone. / JA: 初期管理者アカウントは誰からも編集できない。
    if (isSuper(u)) return false
    if (me?.role === 'admin') return isSuper(me) || u.role !== 'admin'
    const targetRank = u.role === 'admin' ? 0 : (u.permission_level ?? 100)
    return myRank < targetRank
  }

  if (users.length === 0) {
    return <p className="text-sm text-gray-400 text-center py-8">{t('users.no_users')}</p>
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px]">
        <thead>
          <tr className="border-b border-pastel-blue/20 pb-2 text-left text-xs font-bold text-gray-400 dark:border-dream-border">
            <th className="whitespace-nowrap px-2.5 pb-3 pl-2">{t('users.username')}</th>
            <th className="whitespace-nowrap px-2.5 pb-3">{t('users.display_name')}</th>
            {/* EN: Account type and assigned roles columns. JA: アカウント種別とロール列。 */}
            <th className="whitespace-nowrap px-2.5 pb-3">{t('users.account_type')}</th>
            <th className="whitespace-nowrap px-2.5 pb-3">{t('users.roles_section_label')}</th>
            <th className="whitespace-nowrap px-2.5 pb-3">{t('users.status')}</th>
            <th className="whitespace-nowrap px-2.5 pb-3">{t('users.permission_level')}</th>
            <th className="hidden whitespace-nowrap px-2.5 pb-3 xl:table-cell">{t('users.last_login')}</th>
            <th className="hidden whitespace-nowrap px-2.5 pb-3 2xl:table-cell">{t('users.created_at')}</th>
            <th className="hidden whitespace-nowrap px-2.5 pb-3 2xl:table-cell">{t('users.updated_at')}</th>
            <th className="whitespace-nowrap px-2.5 pb-3 pr-2">{t('users.actions')}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-pastel-blue/10 dark:divide-dream-border">
          {users.map(u => {
            const assigned = u.roles || []
            const shown = assigned.slice(0, 3)
            const extra = Math.max(0, assigned.length - shown.length)
            return (
              <tr key={u.id} className="transition-colors hover:bg-pastel-blue/5 dark:hover:bg-dream-surface/50">
                <td className="px-2.5 py-3 pl-2 font-bold text-gray-700 dark:text-white">{u.username}</td>
                <td className="px-2.5 py-3 text-gray-500 dark:text-gray-400">{u.display_name || '-'}</td>
                <td className="px-2.5 py-3">
                  {/* EN: Account type badge. JA: アカウント種別バッジ。 */}
                  <span className={`whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-bold ${u.role === 'admin' ? 'bg-purple-100 text-purple-700 dark:bg-purple-900/30 dark:text-purple-300' : 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300'}`}>
                    {u.role === 'admin' ? t('users.account_type_admin') : t('users.account_type_user')}
                  </span>
                </td>
                <td className="px-2.5 py-3">
                  {shown.length === 0 ? (
                    <span className="text-xs text-gray-300 dark:text-gray-600" title={t('users.no_roles_assigned')}>-</span>
                  ) : (
                    <div className="flex max-w-[240px] flex-wrap gap-1 xl:max-w-[280px]">
                      {shown.map(r => (
                        <span
                          key={r.id}
                          className={`inline-flex items-center gap-1 text-[10px] font-bold px-1.5 py-0.5 rounded ${
                            r.is_system_role
                              ? 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-300'
                              : 'bg-pastel-blue/20 text-blue-700 dark:text-blue-200'
                          }`}
                          title={r.name}
                        >
                          {r.is_system_role && <Lock size={9} />}
                          {r.name}
                        </span>
                      ))}
                      {extra > 0 && (
                        <span className="text-[10px] font-bold text-gray-400">+{extra}</span>
                      )}
                    </div>
                  )}
                </td>
                <td className="px-2.5 py-3">
                  <span className={`whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-bold ${u.is_active ? 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400' : 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400'}`}>
                    {u.is_active ? t('users.active') : t('users.inactive')}
                  </span>
                </td>
                <td className="px-2.5 py-3">
                  {u.role === 'admin'
                    ? <span className="whitespace-nowrap rounded-full bg-purple-100 px-2.5 py-1 text-xs font-bold text-purple-700 dark:bg-purple-900/30 dark:text-purple-300">{t('users.permission_admin')}</span>
                    : <span className="whitespace-nowrap text-xs font-bold text-gray-600 dark:text-gray-300">{t('users.permission_display', { level: u.permission_level })}</span>
                  }
                </td>
                <td className="hidden whitespace-nowrap px-2.5 py-3 text-xs text-gray-400 xl:table-cell">{fmt(u.last_login)}</td>
                <td className="hidden whitespace-nowrap px-2.5 py-3 text-xs text-gray-400 2xl:table-cell">{fmt(u.created_at)}</td>
                <td className="hidden whitespace-nowrap px-2.5 py-3 text-xs text-gray-400 2xl:table-cell">{fmt(u.updated_at)}</td>
                <td className="px-2.5 py-3 pr-2">
                  <div className="flex items-center gap-1">
                    {onInspectPermissions && (
                      <button
                        type="button"
                        onClick={() => onInspectPermissions(u)}
                        className="p-1.5 rounded-lg hover:bg-purple-100 text-purple-500 dark:hover:bg-purple-900/30 dark:text-purple-300"
                        aria-label={t('users.inspect_permissions')}
                        title={t('users.inspect_permissions')}
                      >
                        <ShieldCheck size={14} />
                      </button>
                    )}
                    {canUpdate && canEditTarget(u) && (
                      <button onClick={() => onEdit(u)}
                        className="rounded-lg p-1.5 text-blue-400 hover:bg-blue-100 dark:text-blue-300 dark:hover:bg-blue-900/30"
                        aria-label={t('users.edit')} title={t('users.edit')}>
                        <Pencil size={14} />
                      </button>
                    )}
                    {/* EN: Deletion protection for super admins is enforced via isSuper(). / JA: 初期 admin の削除制限は isSuper() で判定済み。 */}
                    {canDelete && canEditTarget(u) && u.id !== me?.id && (
                      <button onClick={() => onDelete(u)}
                        className="rounded-lg p-1.5 text-red-400 hover:bg-red-100 dark:text-red-300 dark:hover:bg-red-900/30"
                        aria-label={t('users.delete_confirm')} title={t('users.delete_confirm')}>
                        <Trash2 size={14} />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
