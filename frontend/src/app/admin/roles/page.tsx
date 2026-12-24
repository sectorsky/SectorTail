'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Roles, the named sets of permissions that are given to users and groups.
 * JA: ユーザーやグループに付ける、権限をまとめた「ロール」の管理画面。
 */
import { useCallback, useEffect, useState } from 'react'
import { Copy, Lock, Plus, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import AccessCard from '@/components/rbac/AccessCard'
import AccessManagementTabs from '@/components/rbac/AccessManagementTabs'
import type { ServerOption } from '@/components/rbac/grantTypes'
import { roleDescription } from '@/components/rbac/roleDescription'
import RoleEditModal, { type RoleCloneDraft } from '@/components/roles/RoleEditModal'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { roleApi, serverApi, serverScopeApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { Role, ServerScope } from '@/types'

const NAMES_SHOWN = 3

export default function RolesPage() {
  const { t } = useI18n()
  const { hasPermission } = useAuth()
  const { formatDateTZ } = useAppSettings()
  const [roles, setRoles] = useState<Role[] | null>(null)
  const [servers, setServers] = useState<ServerOption[]>([])
  const [editor, setEditor] = useState<{ role?: Role; clone?: RoleCloneDraft } | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Role | null>(null)
  const [deleting, setDeleting] = useState(false)
  const canCreate = hasPermission('role.create')

  const load = useCallback(async () => {
    try {
      setRoles((await roleApi.list()).data)
    } catch (err) {
      setRoles((current) => current ?? [])
      toast.error(extractErrorMessage(err, t('roles.load_error'), t))
    }
  }, [t])
  useEffect(() => { void load() }, [load])
  useEffect(() => { serverApi.list().then(({ data }) => setServers(data)).catch(() => {}) }, [])

  const clone = async (role: Role) => {
    const scope = role.server_scope ?? await serverScopeApi.getRoleScope(role.id)
      .then(({ data }) => data as ServerScope)
      .catch(() => ({ allow_all: true, server_ids: [] as string[] }))
    setEditor({ clone: { name: `${role.name}-copy`, description: role.description || '', permissions: role.permissions || [], server_scope: { allow_all: scope.allow_all, server_ids: scope.server_ids ?? [] } } })
  }
  const confirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await roleApi.remove(deleteTarget.id)
      toast.success(t('roles.delete_success'))
      setDeleteTarget(null)
      await load()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('roles.delete_error'), t))
    } finally {
      setDeleting(false)
    }
  }
  const scopeText = (role: Role) => {
    if (role.server_scope?.allow_all) return t('roles.scope_all_label')
    const names = (role.server_scope?.server_ids ?? []).map((id) => {
      const server = servers.find((item) => item.id === id)
      return server?.display_name || server?.name || id
    })
    if (names.length === 0) return t('roles.scope_none_label')
    return names.slice(0, NAMES_SHOWN).join(t('ui.list_separator')) + (names.length > NAMES_SHOWN ? t('roles.scope_more_suffix', { count: names.length - NAMES_SHOWN }) : '')
  }

  return (
    <AppLayout requiredPermission="role.read" title={t('nav.admin_group_access')} maxWidth="form">
      <div className="space-y-5">
        <AccessManagementTabs
          active="roles"
          actions={canCreate && (
            <button type="button" onClick={() => setEditor({})} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm"><Plus size={18} aria-hidden="true" /> {t('roles.add_role')}</button>
          )}
        />
        {!roles ? <LoadingSpinner className="py-12" /> : roles.length === 0 ? (
          <p className="card-puffy px-6 py-10 text-center text-sm font-semibold text-gray-700 dark:text-gray-200">{t('roles.no_roles')}</p>
        ) : (
          <ul className="space-y-4">
            {roles.map((role) => (
              <AccessCard
                key={role.id}
                name={role.name}
                description={roleDescription(role, t)}
                badge={role.is_system_role && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-bold text-amber-900 dark:bg-amber-900/30 dark:text-amber-100"><Lock size={13} aria-hidden="true" /> {t('roles.system_role_short')}</span>
                )}
                facts={[
                  { label: t('roles.col_users'), value: t('rbac.people', { count: role.user_count ?? 0 }) },
                  { label: t('roles.col_accessible_servers'), value: scopeText(role) },
                  { label: t('roles.col_permissions'), value: t('rbac.items', { count: role.permissions?.length ?? 0 }) },
                  { label: t('roles.col_updated'), value: role.updated_at ? formatDateTZ(role.updated_at) : '—' },
                ]}
                onEdit={hasPermission('role.update') ? () => setEditor({ role }) : undefined}
                menu={[
                  { key: 'clone', label: t('roles.clone'), icon: Copy, onSelect: () => void clone(role), hidden: !canCreate },
                  { key: 'delete', label: t('common.delete'), icon: Trash2, danger: true, onSelect: () => setDeleteTarget(role), hidden: !hasPermission('role.delete') || role.is_system_role },
                ]}
              />
            ))}
          </ul>
        )}
      </div>

      {editor && <RoleEditModal role={editor.role} clone={editor.clone} servers={servers} onClose={() => setEditor(null)} onSaved={() => { setEditor(null); void load() }} />}
      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        title={t('roles.delete_title')}
        description={deleteTarget ? t('roles.delete_confirm_name', { name: deleteTarget.name }) : ''}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={deleting}
        onConfirm={() => void confirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </AppLayout>
  )
}
