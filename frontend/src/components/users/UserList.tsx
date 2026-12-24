'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: People who can sign in, with their roles and the actions the reader is allowed to take on each of them.
 * JA: ログインできる人の一覧。それぞれのロールと、閲覧者に許された操作を表示する。
 */
import { Pencil, ShieldCheck, Trash2 } from 'lucide-react'
import ActionMenu from '@/components/ui/ActionMenu'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { cn } from '@/lib/utils'
import type { User } from '@/types'

const SUPERUSER_USERNAME = 'admin'
const isSuperuser = (user?: { username?: string; role?: string } | null) => user?.username === SUPERUSER_USERNAME && user.role === 'admin'

/**
 * EN: A smaller level is stronger. Nobody edits themselves, the first administrator, or someone of the same level or above.
 * JA: 数字が小さいほど強い。自分自身、最初の管理者、同じ強さ以上の人は編集できない。
 */
export function canEditUser(me: { id?: string; username?: string; role?: string; permission_level?: number } | null, target: User): boolean {
  if (target.id === me?.id || isSuperuser(target)) return false
  if (me?.role === 'admin') return isSuperuser(me) || target.role !== 'admin'
  return (me?.permission_level ?? 100) < (target.role === 'admin' ? 0 : target.permission_level ?? 100)
}

interface UserListProps {
  users: User[]
  canUpdate: boolean
  canDelete: boolean
  onEdit: (user: User) => void
  onDelete: (user: User) => void
  onInspect: (user: User) => void
}

export default function UserList({ users, canUpdate, canDelete, onEdit, onDelete, onInspect }: UserListProps) {
  const { t } = useI18n()
  const { user: me } = useAuth()
  const { formatDateTZ } = useAppSettings()
  if (users.length === 0) return <p className="card-puffy px-6 py-10 text-center text-sm font-semibold text-gray-700 dark:text-gray-200">{t('users.no_users')}</p>

  return (
    <ul className="card-puffy divide-y divide-pastel-blue/30 px-4 dark:divide-dream-border sm:px-5">
      {users.map((user) => {
        const editable = canEditUser(me, user)
        const name = user.display_name || user.username
        const admin = user.role === 'admin'
        const roles = (user.roles ?? []).map((role) => role.name)
        const dates = [
          t('users.last_login_at', { time: user.last_login ? formatDateTZ(user.last_login) : t('users.never') }),
          user.created_at && t('users.created_on', { time: formatDateTZ(user.created_at) }),
          user.updated_at && t('users.updated_on', { time: formatDateTZ(user.updated_at) }),
        ].filter(Boolean) as string[]
        return (
          <li key={user.id} className="flex flex-wrap items-center gap-x-4 gap-y-3 py-4">
            <span aria-hidden="true" className={cn('flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-pastel-blue to-pastel-pink text-base font-black text-ink', !user.is_active && 'opacity-40')}>
              {name.slice(0, 1).toUpperCase()}
            </span>
            <div className="min-w-0 flex-1 basis-48 space-y-0.5">
              <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-base font-extrabold text-gray-800 dark:text-white">
                <span className="break-all">{name}</span>
                {user.display_name && user.display_name !== user.username && <span className="break-all text-sm font-semibold text-gray-600 dark:text-gray-300">@{user.username}</span>}
                {user.id === me?.id && <Tag>{t('users.you')}</Tag>}
                {admin && <Tag tone="bg-pastel-pink/60 text-ink dark:bg-dream-neon-pink/25 dark:text-dream-neon-pink">{t('users.account_type_admin')}</Tag>}
                {!user.is_active && <Tag tone="bg-gray-200 text-gray-700 dark:bg-dream-border dark:text-gray-200">{t('users.inactive')}</Tag>}
              </p>
              <p className="break-words text-sm text-gray-700 dark:text-gray-200">
                {admin ? t('users.admin_can_all') : `${roles.length > 0 ? roles.join(t('ui.list_separator')) : t('users.no_roles_assigned')} / ${t('users.permission_display', { level: user.permission_level ?? 100 })}`}
              </p>
              <p className="text-sm text-gray-600 dark:text-gray-300">
                {dates[0]}<span className="hidden lg:inline">{dates.slice(1).map((text) => ` / ${text}`)}</span>
              </p>
            </div>
            <div className="ml-auto flex items-center gap-2">
              {canUpdate && editable && (
                <button type="button" onClick={() => onEdit(user)} aria-label={t('users.edit_name', { name })} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
                  <Pencil size={16} aria-hidden="true" /> {t('users.edit')}
                </button>
              )}
              <ActionMenu
                label={t('users.more_actions', { name })}
                items={[
                  { key: 'inspect', label: t('users.inspect_permissions'), icon: ShieldCheck, onSelect: () => onInspect(user) },
                  { key: 'delete', label: t('common.delete'), icon: Trash2, danger: true, onSelect: () => onDelete(user), hidden: !canDelete || !editable },
                ]}
              />
            </div>
          </li>
        )
      })}
    </ul>
  )
}

function Tag({ tone = 'bg-pastel-blue/40 text-ink dark:bg-dream-neon-blue/25 dark:text-dream-neon-blue', children }: { tone?: string; children: string }) {
  return <span className={cn('shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold', tone)}>{children}</span>
}
