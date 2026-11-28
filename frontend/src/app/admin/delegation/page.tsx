'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Role delegation policy administration page configuring user assignment constraints, pause state, and expiry.
 * JA: ユーザー管理操作の割り当て制約、一時停止状態、および有効期限を管理する権限委任ポリシー管理ページ。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Plus, Trash2, Pencil, Info, PauseCircle, PlayCircle } from 'lucide-react'
import toast from 'react-hot-toast'
import AppLayout from '@/components/layout/AppLayout'
import AccessManagementTabs from '@/components/rbac/AccessManagementTabs'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import DelegationEditModal from '@/components/admin/DelegationEditModal'
import { delegationApi, roleApi, serverApi, userApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { extractErrorMessage, formatDate, langToBcp47 } from '@/lib/utils'
import type { DelegationRule, DelegationSummary, Permission, Role, User } from '@/types'

/**
 * EN: Permission delegation administration page component.
 * JA: 権限委任ポリシー管理ページコンポーネント。
 */
export default function DelegationPage() {
  const { t, lang } = useI18n()
  const { timezone } = useAppSettings()
  const locale = langToBcp47(lang)
  const { hasPermission } = useAuth()
  const [rules, setRules] = useState<DelegationRule[]>([])
  const [users, setUsers] = useState<User[]>([])
  const [roles, setRoles] = useState<Role[]>([])
  const [permMaster, setPermMaster] = useState<Permission[]>([])
  const [servers, setServers] = useState<{ id: string; name: string; display_name?: string }[]>([])
  const [mySummary, setMySummary] = useState<DelegationSummary | null>(null)
  const [loading, setLoading] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [editTarget, setEditTarget] = useState<DelegationRule | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<DelegationRule | null>(null)
  const [togglingId, setTogglingId] = useState<string | null>(null)

  const canCreate = hasPermission('delegation.create')
  const canUpdate = hasPermission('delegation.update')
  const canDelete = hasPermission('delegation.delete')

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const [ruleRes, mineRes] = await Promise.all([delegationApi.list(), delegationApi.mine()])
      setRules(ruleRes.data as DelegationRule[])
      setMySummary(mineRes.data as DelegationSummary)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('delegation.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => { void load() }, [load])

  useEffect(() => {
    Promise.allSettled([userApi.list(), roleApi.list(), roleApi.permissions(), serverApi.list()])
      .then(([u, r, p, s]) => {
        if (u.status === 'fulfilled') setUsers(u.value.data as User[])
        if (r.status === 'fulfilled') setRoles(r.value.data as Role[])
        if (p.status === 'fulfilled') setPermMaster(p.value.data as Permission[])
        if (s.status === 'fulfilled') setServers(s.value.data as { id: string; name: string; display_name?: string }[])
      })
      .catch(() => {})
  }, [])

  const usernameMap = useMemo(() => {
    const m: Record<string, string> = {}
    for (const u of users) m[u.id] = u.display_name || u.username
    return m
  }, [users])

  const serverNameMap = useMemo(() => {
    const m: Record<string, string> = {}
    for (const s of servers) m[s.id] = s.display_name || s.name || s.id
    return m
  }, [servers])

  const confirmDelete = async () => {
    if (!deleteTarget) return
    try {
      await delegationApi.remove(deleteTarget.id)
      toast.success(t('delegation.delete_success'))
      setDeleteTarget(null)
      void load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('delegation.delete_error'), t))
    }
  }

  const toggleActive = async (r: DelegationRule) => {
    if (togglingId) return
    setTogglingId(r.id)
    try {
      const nextActive = !(r.is_active ?? true)
      await delegationApi.update(r.id, { is_active: nextActive })
      toast.success(nextActive ? t('delegation.resumed_success') : t('delegation.paused_success'))
      void load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('delegation.update_error'), t))
    } finally {
      setTogglingId(null)
    }
  }

  const renderServers = (ids: string[]) => {
    if (ids.includes('*')) return t('delegation.all_servers')
    if (ids.length === 0) return '—'
    return ids.map((id) => serverNameMap[id] || id).join(', ')
  }

  return (
    <AppLayout title={t('delegation.title')} maxWidth="standard">
      <div className="space-y-4">
        <AccessManagementTabs active="delegation" />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-gray-500 dark:text-gray-400">{t('delegation.description')}</p>
          {canCreate && (
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => { setEditTarget(null); setShowCreate(true) }}
              className="btn-puffy ml-auto flex items-center gap-2 px-4 py-2.5 text-sm font-bold text-gray-700"
            >
              <Plus size={14} /> {t('delegation.add_rule')}
            </motion.button>
          )}
        </div>

        {mySummary && mySummary.active && (
          <div className="card-puffy flex flex-wrap items-center gap-x-6 gap-y-2 p-4">
            <span className="inline-flex items-center gap-1.5 text-xs font-black text-gray-700 dark:text-gray-200">
              <Info size={13} className="text-blue-400" /> {t('delegation.my_delegation')}
            </span>
            <span className="text-xs text-gray-500 dark:text-gray-300">
              {t('delegation.my_max_level', { level: mySummary.max_permission_level })}
            </span>
            <span className="text-xs text-gray-500 dark:text-gray-300">
              {t('delegation.my_roles_count', { count: mySummary.allowed_role_ids.length })}
            </span>
            <span className="text-xs text-gray-500 dark:text-gray-300">
              {t('delegation.my_permissions_count', { count: mySummary.allowed_permission_keys.length })}
            </span>
            <span className="text-xs text-gray-500 dark:text-gray-300">
              {t('delegation.my_servers', {
                servers: mySummary.allowed_server_ids.includes('*')
                  ? t('delegation.my_servers_all')
                  : mySummary.allowed_server_ids.map((id) => serverNameMap[id] || id).join(', ') || '—',
              })}
            </span>
          </div>
        )}

        <div className="card-puffy p-4">
          {loading ? (
            <LoadingSpinner className="py-8" />
          ) : rules.length === 0 ? (
            <p className="py-6 text-center text-sm text-gray-400">{t('delegation.no_rules')}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-sm">
                <thead>
                  <tr className="text-left text-xs font-black uppercase tracking-wider text-gray-400">
                    <th className="whitespace-nowrap px-3 py-2">{t('delegation.col_granter')}</th>
                    <th className="whitespace-nowrap px-3 py-2">{t('delegation.col_delegatee')}</th>
                    <th className="whitespace-nowrap px-3 py-2">{t('delegation.col_status')}</th>
                    <th className="whitespace-nowrap px-3 py-2">{t('delegation.col_max_level')}</th>
                    <th className="whitespace-nowrap px-3 py-2">{t('delegation.col_roles')}</th>
                    <th className="whitespace-nowrap px-3 py-2">{t('delegation.col_permissions')}</th>
                    <th className="whitespace-nowrap px-3 py-2">{t('delegation.col_servers')}</th>
                    <th className="whitespace-nowrap px-3 py-2 text-right">{t('delegation.col_actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {rules.map((r) => {
                    const active = r.is_active !== false
                    const expired = Boolean(r.is_expired)
                    return (
                      <tr key={r.id} className={`border-t border-pastel-blue/10 dark:border-dream-border ${!active || expired ? 'opacity-70' : ''}`}>
                        <td className="px-3 py-2 font-bold text-gray-800 dark:text-white">{usernameMap[r.granter_id] || r.granter_name}</td>
                        <td className="px-3 py-2 font-bold text-gray-800 dark:text-white">{usernameMap[r.delegatee_id] || r.delegatee_name}</td>
                        <td className="px-3 py-2 text-xs">
                          <div className="flex flex-col gap-1">
                            <span
                              className={`inline-flex w-fit rounded-full px-2.5 py-0.5 text-[11px] font-black ${
                                expired
                                  ? 'bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300'
                                  : !active
                                    ? 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300'
                                    : 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300'
                              }`}
                            >
                              {expired
                                ? t('delegation.status_expired')
                                : !active
                                  ? t('delegation.status_paused')
                                  : t('delegation.status_active')}
                            </span>
                            {r.expires_at && (
                              <span className="text-[10px] text-gray-400">
                                {t('delegation.expires_on', { date: formatDate(r.expires_at, timezone, locale) })}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-3 py-2 text-gray-600 dark:text-gray-300">{r.max_permission_level}</td>
                        <td className="max-w-[160px] truncate px-3 py-2 text-xs text-gray-600 dark:text-gray-300 xl:max-w-[240px] 2xl:max-w-[300px]" title={(r.allowed_roles || []).map((x) => x.name).join(', ')}>
                          {r.allowed_roles && r.allowed_roles.length > 0 ? r.allowed_roles.map((x) => x.name).join(', ') : '—'}
                        </td>
                        <td className="max-w-[160px] truncate px-3 py-2 text-xs text-gray-600 dark:text-gray-300 xl:max-w-[220px]" title={r.allowed_permission_keys.join(', ')}>
                          {r.allowed_permission_keys.length > 0 ? t('delegation.permissions_count', { count: r.allowed_permission_keys.length }) : '—'}
                        </td>
                        <td className="max-w-[180px] truncate px-3 py-2 text-xs text-gray-600 dark:text-gray-300 xl:max-w-[280px]" title={renderServers(r.allowed_server_ids)}>{renderServers(r.allowed_server_ids)}</td>
                        <td className="px-3 py-2 text-right">
                          <div className="inline-flex items-center gap-1">
                            {canUpdate && (
                              <>
                                <button
                                  type="button"
                                  disabled={togglingId === r.id}
                                  onClick={() => void toggleActive(r)}
                                  className="rounded-xl p-2 text-amber-500 hover:bg-amber-50 disabled:opacity-50 dark:hover:bg-amber-500/10"
                                  title={active ? t('delegation.pause_btn') : t('delegation.resume_btn')}
                                >
                                  {active ? <PauseCircle size={15} /> : <PlayCircle size={15} />}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => { setShowCreate(false); setEditTarget(r) }}
                                  className="rounded-xl p-2 text-blue-500 hover:bg-pastel-blue/20 dark:hover:bg-dream-surface"
                                  title={t('delegation.edit_modal_title')}
                                >
                                  <Pencil size={14} />
                                </button>
                              </>
                            )}
                            {canDelete && (
                              <button
                                type="button"
                                onClick={() => setDeleteTarget(r)}
                                className="rounded-xl p-2 text-red-400 hover:bg-red-50 dark:hover:bg-red-900/30"
                                title={t('common.delete')}
                              >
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
          )}
        </div>
      </div>

      <AnimatePresence>
        {(showCreate || editTarget) && (
          <DelegationEditModal
            rule={showCreate ? null : editTarget}
            users={users}
            roles={roles}
            permMaster={permMaster}
            servers={servers}
            onClose={() => { setShowCreate(false); setEditTarget(null) }}
            onSaved={() => { setShowCreate(false); setEditTarget(null); void load() }}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('common.delete')}
        description={t('delegation.delete_confirm')}
        confirmLabel={t('common.delete')}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={confirmDelete}
      />
    </AppLayout>
  )
}
