'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Role management administration page (/admin/roles) with permission presets, cloning, and scope controls.
 * JA: ロール一覧表示、プリセット適用、既存ロール複製、およびサーバースコープ設定を提供するロール管理画面 (/admin/roles)。
 */
import { useCallback, useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Plus, ShieldCheck, Trash2, Pencil, Lock, Copy } from 'lucide-react'
import toast from 'react-hot-toast'
import AppLayout from '@/components/layout/AppLayout'
import AccessManagementTabs from '@/components/rbac/AccessManagementTabs'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import RoleEditModal, { type RoleCloneDraft } from '@/components/roles/RoleEditModal'
import { roleApi, serverApi, serverScopeApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { extractErrorMessage } from '@/lib/utils'
import type { Role, ServerScope } from '@/types'

/**
 * EN: Renders RBAC role table with preset-enabled creation, cloning, editing, and modal confirmation deletion.
 * JA: プリセット作成、複製、編集、および確認モーダルによる削除を備えたロール管理画面を描画。
 */
export default function RolesPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const { formatDateTZ } = useAppSettings()
  const [roles, setRoles] = useState<Role[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [cloneDraft, setCloneDraft] = useState<RoleCloneDraft | undefined>(undefined)
  const [editTarget, setEditTarget] = useState<Role | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Role | null>(null)
  const [deleting, setDeleting] = useState(false)
  const [loading, setLoading] = useState(false)

  const canCreate = hasPermission('role.create')
  const canUpdate = hasPermission('role.update')
  const canDelete = hasPermission('role.delete')

  const [serverNameMap, setServerNameMap] = useState<Record<string, string>>({})

  useEffect(() => {
    serverApi
      .list()
      .then(res => {
        const m: Record<string, string> = {}
        for (const s of res.data as Array<{ id: string; display_name?: string; name?: string }>) {
          m[s.id] = s.display_name || s.name || s.id
        }
        setServerNameMap(m)
      })
      .catch(() => {})
  }, [])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await roleApi.list()
      setRoles(res.data as Role[])
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('roles.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    load()
  }, [load])

  const handleClone = async (r: Role) => {
    let scope = r.server_scope
    if (!scope) {
      try {
        const res = await serverScopeApi.getRoleScope(r.id)
        const s = res.data as ServerScope
        scope = { allow_all: !!s.allow_all, server_ids: s.server_ids || [] }
      } catch {
        scope = { allow_all: true, server_ids: [] }
      }
    }
    setCloneDraft({
      name: `${r.name}-copy`,
      description: r.description || '',
      permissions: r.permissions || [],
      server_scope: scope,
    })
    setShowCreate(true)
  }

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await roleApi.remove(deleteTarget.id)
      toast.success(t('roles.delete_success'))
      setDeleteTarget(null)
      await load()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('roles.delete_error'), t))
    } finally {
      setDeleting(false)
    }
  }

  return (
    <AppLayout title={t('roles.title')} maxWidth="standard">
      <div className="space-y-4">
        <AccessManagementTabs active="roles" />

        <div className="flex flex-wrap items-center gap-2">
          <p className="text-sm text-gray-500 dark:text-gray-400">
            {t('roles.page_description')}
          </p>
          {canCreate && (
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => {
                setCloneDraft(undefined)
                setShowCreate(true)
              }}
              className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2 ml-auto"
            >
              <Plus size={14} /> {t('roles.add_role')}
            </motion.button>
          )}
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <LoadingSpinner className="py-10" />
          ) : roles.length === 0 ? (
            <p className="text-sm text-gray-400 text-center py-6">{t('roles.no_roles')}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead>
                  <tr className="text-left text-xs font-black text-gray-400 uppercase tracking-wider">
                    <th className="px-3 py-2">{t('roles.col_name')}</th>
                    <th className="px-3 py-2">{t('roles.col_description')}</th>
                    <th className="px-3 py-2 whitespace-nowrap min-w-[120px]">{t('roles.col_accessible_servers')}</th>
                    <th className="px-3 py-2 whitespace-nowrap min-w-[64px]">{t('roles.col_users')}</th>
                    <th className="px-3 py-2">{t('roles.col_updated')}</th>
                    <th className="px-3 py-2 text-right">{t('roles.col_actions')}</th>
                  </tr>
                </thead>
                <tbody>
                  {roles.map(r => (
                    <tr key={r.id} className="border-t border-pastel-blue/10 dark:border-dream-border">
                      <td className="px-3 py-2 font-bold text-gray-800 dark:text-white">
                        <span className="inline-flex items-center gap-1.5">
                          <ShieldCheck size={14} className="text-blue-400" />
                          {r.name}
                          {r.is_system_role && (
                            <span
                              title={t('roles.system_role')}
                              className="inline-flex items-center gap-1 text-[10px] font-black px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-900/30 text-amber-700 dark:text-dream-neon-yellow"
                            >
                              <Lock size={10} /> {t('roles.system_role_short')}
                            </span>
                          )}
                        </span>
                      </td>
                      <td className="max-w-[240px] truncate px-3 py-2 text-gray-600 dark:text-gray-300 lg:max-w-[320px] xl:max-w-[440px] 2xl:max-w-[560px]" title={r.description || undefined}>
                        {r.description || <span className="text-gray-300 dark:text-gray-600">—</span>}
                      </td>
                      <td className="px-3 py-2 text-xs text-gray-600 dark:text-gray-300">
                        {(() => {
                          if (r.server_scope?.allow_all) return t('roles.scope_all_label')
                          const ids = r.server_scope?.server_ids ?? []
                          if (ids.length === 0) return t('roles.scope_none_label')
                          const names = ids.map(id => serverNameMap[id] || id)
                          return (
                            <span title={names.join(', ')}>
                              {names.slice(0, 3).join(', ')}
                              {names.length > 3 && t('roles.scope_more_suffix', { count: names.length - 3 })}
                            </span>
                          )
                        })()}
                      </td>
                      <td className="px-3 py-2 text-gray-600 dark:text-gray-300">{r.user_count}</td>
                      <td className="whitespace-nowrap px-3 py-2 text-xs text-gray-500 dark:text-gray-400">
                        {r.updated_at ? formatDateTZ(r.updated_at) : '—'}
                      </td>
                      <td className="px-3 py-2 text-right">
                        <div className="inline-flex items-center gap-1">
                          {canCreate && (
                            <button
                              type="button"
                              onClick={() => void handleClone(r)}
                              className="p-2 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-surface text-gray-500 dark:text-gray-300"
                              title={t('roles.clone')}
                              aria-label={t('roles.clone')}
                            >
                              <Copy size={14} />
                            </button>
                          )}
                          {canUpdate && (
                            <button
                              type="button"
                              onClick={() => setEditTarget(r)}
                              className="p-2 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-surface text-blue-500"
                              title={t('roles.edit')}
                              aria-label={t('roles.edit')}
                            >
                              <Pencil size={14} />
                            </button>
                          )}
                          {canDelete && !r.is_system_role && (
                            <button
                              type="button"
                              onClick={() => setDeleteTarget(r)}
                              className="p-2 rounded-xl hover:bg-red-50 dark:hover:bg-red-900/30 text-red-400"
                              title={t('roles.delete')}
                              aria-label={t('roles.delete')}
                            >
                              <Trash2 size={14} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      <AnimatePresence>
        {showCreate && (
          <RoleEditModal
            mode="create"
            initialClone={cloneDraft}
            onClose={() => {
              setShowCreate(false)
              setCloneDraft(undefined)
            }}
            onSaved={() => {
              setShowCreate(false)
              setCloneDraft(undefined)
              load()
            }}
          />
        )}
        {editTarget && (
          <RoleEditModal
            mode="edit"
            role={editTarget}
            onClose={() => setEditTarget(null)}
            onSaved={() => {
              setEditTarget(null)
              load()
            }}
          />
        )}
      </AnimatePresence>

      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        title={t('roles.delete')}
        description={deleteTarget ? t('roles.delete_confirm_name', { name: deleteTarget.name }) : ''}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={deleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => {
          if (!deleting) setDeleteTarget(null)
        }}
      />
    </AppLayout>
  )
}
