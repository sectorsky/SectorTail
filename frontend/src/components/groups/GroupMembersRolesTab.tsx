'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tab panels for staging group member selection and role assignments inside GroupEditModal.
 * JA: グループ編集モーダル内でメンバー選択およびロール割り当てをステージングするタブパネル群。
 */
import type { Dispatch, SetStateAction } from 'react'
import { Lock } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { getPermissionLabel } from '@/components/rbac/PermissionPicker'
import type { Permission, Role, User } from '@/types'

interface GroupMembersRolesTabProps {
  activeTab: 'basic' | 'members' | 'roles' | 'grants'
  isCreateMode: boolean
  users: User[]
  roles: Role[]
  permMaster: Permission[]
  selectedMembers: Set<string>
  setSelectedMembers: Dispatch<SetStateAction<Set<string>>>
  selectedRoles: Set<string>
  setSelectedRoles: Dispatch<SetStateAction<Set<string>>>
  canEditMembers: boolean
  canEditRoles: boolean
}

function toggleSetItem(setter: Dispatch<SetStateAction<Set<string>>>, id: string) {
  setter(prev => {
    const next = new Set(prev)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    return next
  })
}

/**
 * EN: Renders members and roles assignment tabs using persistent hidden visibility to preserve staged state.
 * JA: 編集中の選択状態を保持するため hidden 切替方式でメンバー・ロールタブを描画。
 */
export default function GroupMembersRolesTab({
  activeTab,
  isCreateMode,
  users,
  roles,
  permMaster,
  selectedMembers,
  setSelectedMembers,
  selectedRoles,
  setSelectedRoles,
  canEditMembers,
  canEditRoles,
}: GroupMembersRolesTabProps) {
  const { t } = useI18n()

  const permDescMap = new Map(permMaster.map(p => [p.key, p.description]))
  const rolePermKeys = Array.from(
    new Set(roles.filter(r => selectedRoles.has(r.id)).flatMap(r => r.permissions || [])),
  ).sort()

  return (
    <>
      <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'members' ? '' : 'hidden'}`}>
        <div className="space-y-4">
          <p className="text-[11px] text-gray-400">
            {isCreateMode ? t('groups.members_hint_create') : t('groups.members_hint')}
          </p>
          <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-3 max-h-[260px] overflow-y-auto space-y-1">
            {users.map(u => {
              const checked = selectedMembers.has(u.id)
              return (
                <label
                  key={u.id}
                  className={`flex items-center gap-2 py-1.5 px-2 rounded-lg ${
                    canEditMembers
                      ? 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/70 cursor-pointer'
                      : 'opacity-70'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={!canEditMembers}
                    onChange={() => toggleSetItem(setSelectedMembers, u.id)}
                    className="mt-0.5"
                  />
                  <span className="text-xs font-bold text-gray-700 dark:text-gray-200 flex-1">
                    {u.display_name || u.username}
                  </span>
                  <span className="text-[10px] text-gray-400">{u.username}</span>
                  {u.role === 'admin' && <Lock size={11} className="text-amber-500" />}
                </label>
              )
            })}
            {users.length === 0 && <p className="text-xs text-gray-400">{t('groups.no_members')}</p>}
          </div>
          <p className="text-[11px] text-gray-400">{t('groups.tab_save_hint')}</p>
        </div>
      </div>

      <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'roles' ? '' : 'hidden'}`}>
        <div className="space-y-4">
          <p className="text-[11px] text-gray-400">
            {isCreateMode ? t('groups.roles_hint_create') : t('groups.roles_hint')}
          </p>
          <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-3 max-h-[260px] overflow-y-auto space-y-1">
            {roles.map(r => {
              const checked = selectedRoles.has(r.id)
              return (
                <label
                  key={r.id}
                  className={`flex items-center gap-2 py-1.5 px-2 rounded-lg ${
                    canEditRoles
                      ? 'hover:bg-pastel-blue/10 dark:hover:bg-dream-surface/70 cursor-pointer'
                      : 'opacity-70'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={!canEditRoles || (r.is_system_role && r.name === 'admin')}
                    onChange={() => toggleSetItem(setSelectedRoles, r.id)}
                    className="mt-0.5"
                  />
                  <span className="text-xs font-bold text-gray-700 dark:text-gray-200 flex-1">
                    {r.name}
                  </span>
                  {r.is_system_role && (
                    <span className="inline-flex items-center gap-1 text-[10px] font-black px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-dream-neon-yellow">
                      <Lock size={9} /> {t('roles.system_role_short')}
                    </span>
                  )}
                </label>
              )
            })}
            {roles.length === 0 && <p className="text-xs text-gray-400">{t('groups.no_roles_assigned')}</p>}
          </div>
          <p className="text-[11px] text-gray-400">{t('groups.tab_save_hint')}</p>

          {rolePermKeys.length > 0 && (
            <div>
              <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">
                {t('groups.role_permissions_label')}
              </label>
              <div className="border border-pastel-blue/20 dark:border-dream-border rounded-xl p-2 max-h-[160px] overflow-y-auto space-y-1">
                {rolePermKeys.map(k => (
                  <div key={k} className="flex items-center gap-2 px-2 py-1 rounded-lg text-xs">
                    <span className="w-2 h-2 rounded-full flex-shrink-0 bg-cyan-400" />
                    <span className="font-bold text-gray-700 dark:text-gray-200 flex-1 break-words" title={k}>
                      {getPermissionLabel(k, permDescMap.get(k), t)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  )
}
