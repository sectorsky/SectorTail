'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Rules that let someone else manage users within limits, plus what has been entrusted to the reader.
 * JA: ほかの人に範囲を決めてユーザーの管理をまかせる設定と、自分がまかされている内容の画面。
 */
import { useCallback, useEffect, useState } from 'react'
import { Pause, Play, Plus, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import DelegationEditModal from '@/components/admin/DelegationEditModal'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import AccessCard from '@/components/rbac/AccessCard'
import AccessManagementTabs from '@/components/rbac/AccessManagementTabs'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useAccessMaster } from '@/hooks/useAccessMaster'
import { delegationApi } from '@/lib/api'
import { cn, extractErrorMessage } from '@/lib/utils'
import type { DelegationRule, DelegationSummary } from '@/types'

const STATE_TONES = {
  active: 'bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300',
  paused: 'bg-amber-100 text-amber-900 dark:bg-amber-900/30 dark:text-amber-100',
  expired: 'bg-gray-200 text-gray-700 dark:bg-dream-border dark:text-gray-200',
} as const

export default function DelegationPage() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const { user, hasPermission } = useAuth()
  const master = useAccessMaster()
  const [rules, setRules] = useState<DelegationRule[] | null>(null)
  const [mine, setMine] = useState<DelegationSummary | null>(null)
  const [editor, setEditor] = useState<{ rule: DelegationRule | null } | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<DelegationRule | null>(null)
  const [busy, setBusy] = useState(false)
  const canUpdate = hasPermission('delegation.update')

  const load = useCallback(async () => {
    try {
      const [list, own] = await Promise.all([delegationApi.list(), delegationApi.mine()])
      setRules(list.data)
      setMine(own.data)
    } catch (err) {
      setRules((current) => current ?? [])
      toast.error(extractErrorMessage(err, t('delegation.load_error'), t))
    }
  }, [t])
  useEffect(() => { void load() }, [load])

  const run = async (action: () => Promise<unknown>, success: string, failure: string) => {
    if (busy) return
    setBusy(true)
    try {
      await action()
      toast.success(t(success))
      setDeleteTarget(null)
      await load()
    } catch (err) {
      toast.error(extractErrorMessage(err, t(failure), t))
    } finally {
      setBusy(false)
    }
  }
  const userName = (id: string, fallback: string) => {
    const user = master.users.find((item) => item.id === id)
    return user?.display_name || user?.username || fallback
  }
  const serverNames = (ids: string[]) => {
    if (ids.includes('*')) return t('delegation.all_servers')
    return ids.map((id) => {
      const server = master.servers.find((item) => item.id === id)
      return server?.display_name || server?.name || id
    }).join(t('ui.list_separator')) || t('delegation.none')
  }

  return (
    <AppLayout requiredPermission="delegation.read" title={t('nav.admin_group_access')} maxWidth="form">
      <div className="space-y-5">
        <AccessManagementTabs
          active="delegation"
          actions={hasPermission('delegation.create') && (
            <button type="button" onClick={() => setEditor({ rule: null })} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm"><Plus size={18} aria-hidden="true" /> {t('delegation.add_rule')}</button>
          )}
        />
        {mine?.active && user?.role !== 'admin' && (
          <section className="space-y-1.5 rounded-3xl bg-pastel-blue/20 p-5 dark:bg-dream-bg/60">
            <h2 className="text-base font-extrabold text-gray-800 dark:text-white">{t('delegation.my_delegation')}</h2>
            <p className="text-sm text-gray-700 dark:text-gray-200">
              {[
                t('delegation.my_max_level', { level: mine.max_permission_level }),
                t('delegation.my_roles_count', { count: mine.allowed_role_ids.length }),
                t('delegation.my_permissions_count', { count: mine.allowed_permission_keys.length }),
                t('delegation.my_servers', { servers: serverNames(mine.allowed_server_ids) }),
              ].join(' / ')}
            </p>
          </section>
        )}
        {!rules ? <LoadingSpinner className="py-12" /> : rules.length === 0 ? (
          <p className="card-puffy px-6 py-10 text-center text-sm font-semibold text-gray-700 dark:text-gray-200">{t('delegation.no_rules')}</p>
        ) : (
          <ul className="space-y-4">
            {rules.map((rule) => {
              const active = rule.is_active !== false
              const state = rule.is_expired ? 'expired' : active ? 'active' : 'paused'
              return (
                <AccessCard
                  key={rule.id}
                  name={userName(rule.delegatee_id, rule.delegatee_name)}
                  muted={state !== 'active'}
                  badge={<span className={cn('rounded-full px-2.5 py-0.5 text-xs font-bold', STATE_TONES[state])}>{t(`delegation.status_${state}`)}</span>}
                  description={t('delegation.granted_by', { name: userName(rule.granter_id, rule.granter_name) })}
                  facts={[
                    { label: t('delegation.col_roles'), value: rule.allowed_roles?.map((role) => role.name).join(t('ui.list_separator')) || t('delegation.none') },
                    { label: t('delegation.col_servers'), value: serverNames(rule.allowed_server_ids) },
                    { label: t('delegation.col_permissions'), value: rule.allowed_permission_keys.length > 0 ? t('rbac.items', { count: rule.allowed_permission_keys.length }) : t('delegation.none') },
                    { label: t('delegation.col_max_level'), value: t('delegation.level_or_weaker', { level: rule.max_permission_level }) },
                    { label: t('delegation.expires_at_label'), value: rule.expires_at ? formatDateTZ(rule.expires_at) : t('grants.no_expiry') },
                  ]}
                  onEdit={canUpdate ? () => setEditor({ rule }) : undefined}
                  menu={[
                    {
                      key: 'toggle',
                      label: t(active ? 'delegation.pause_btn' : 'delegation.resume_btn'),
                      icon: active ? Pause : Play,
                      hidden: !canUpdate,
                      disabled: busy,
                      onSelect: () => void run(() => delegationApi.update(rule.id, { is_active: !active }), active ? 'delegation.paused_success' : 'delegation.resumed_success', 'delegation.update_error'),
                    },
                    { key: 'delete', label: t('common.delete'), icon: Trash2, danger: true, hidden: !hasPermission('delegation.delete'), onSelect: () => setDeleteTarget(rule) },
                  ]}
                />
              )
            })}
          </ul>
        )}
      </div>

      {editor && <DelegationEditModal {...master} rule={editor.rule} onClose={() => setEditor(null)} onSaved={() => { setEditor(null); void load() }} />}
      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        tone="danger"
        title={t('delegation.delete_title')}
        description={t('delegation.delete_confirm')}
        confirmLabel={t('common.delete')}
        loading={busy}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => { if (deleteTarget) void run(() => delegationApi.remove(deleteTarget.id), 'delegation.delete_success', 'delegation.delete_error') }}
      />
    </AppLayout>
  )
}
