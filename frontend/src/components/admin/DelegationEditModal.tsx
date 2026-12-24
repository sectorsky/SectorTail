'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Lets someone who is not an administrator manage users, within limits set here.
 * JA: 管理者ではない人に、ここで決めた範囲でユーザーの管理をまかせる設定。
 */
import { useId, useState, type FormEvent } from 'react'
import toast from 'react-hot-toast'
import type { ServerOption } from '@/components/rbac/grantTypes'
import PermissionPicker from '@/components/rbac/PermissionPicker'
import ServerScopeField from '@/components/rbac/ServerScopeField'
import { roleDescription } from '@/components/rbac/roleDescription'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CheckList from '@/components/ui/CheckList'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { delegationApi } from '@/lib/api'
import { toggled } from '@/lib/toggleSet'
import { extractErrorMessage } from '@/lib/utils'
import type { DelegationRule, Permission, Role, User } from '@/types'

const ALL_SERVERS = '*'

interface DelegationEditModalProps {
  rule: DelegationRule | null
  users: User[]
  roles: Role[]
  permissions: Permission[]
  servers: ServerOption[]
  onClose: () => void
  onSaved: () => void
}

function isoToLocalInput(iso?: string | null): string {
  const date = iso ? new Date(iso) : null
  if (!date || Number.isNaN(date.getTime())) return ''
  const pad = (value: number) => String(value).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export default function DelegationEditModal({ rule, users, roles, permissions, servers, onClose, onSaved }: DelegationEditModalProps) {
  const { t } = useI18n()
  const formId = useId()
  const storedServers = rule?.allowed_server_ids ?? [ALL_SERVERS]
  const [delegateeId, setDelegateeId] = useState(rule?.delegatee_id || '')
  const [maxLevel, setMaxLevel] = useState(rule?.max_permission_level ?? 100)
  const [roleIds, setRoleIds] = useState<Set<string>>(new Set(rule?.allowed_role_ids))
  const [keys, setKeys] = useState<Set<string>>(new Set(rule?.allowed_permission_keys))
  const [allServers, setAllServers] = useState(storedServers.includes(ALL_SERVERS))
  const [serverIds, setServerIds] = useState<Set<string>>(new Set(storedServers.filter((id) => id !== ALL_SERVERS)))
  const [active, setActive] = useState(rule?.is_active ?? true)
  const [expiresAt, setExpiresAt] = useState(() => isoToLocalInput(rule?.expires_at))
  const [submitting, setSubmitting] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    const payload: Record<string, unknown> = {
      max_permission_level: maxLevel || 100,
      allowed_role_ids: [...roleIds],
      allowed_permission_keys: [...keys],
      allowed_server_ids: allServers ? [ALL_SERVERS] : [...serverIds],
      is_active: active,
      expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
      ...(delegateeId !== rule?.delegatee_id && { delegatee_id: delegateeId }),
    }
    try {
      await (rule ? delegationApi.update(rule.id, payload) : delegationApi.create(payload))
      toast.success(t(rule ? 'delegation.update_success' : 'delegation.create_success'))
      onSaved()
    } catch (err) {
      toast.error(extractErrorMessage(err, t(rule ? 'delegation.update_error' : 'delegation.create_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      title={t(rule ? 'delegation.edit_modal_title' : 'delegation.create_modal_title')}
      footer={(
        <>
          <button type="button" onClick={onClose} disabled={submitting} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={submitting || !delegateeId} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t(submitting ? 'common.saving' : 'delegation.save_btn')}</button>
        </>
      )}
    >
      <form id={formId} onSubmit={submit} className="space-y-6">
        <Field label={t('delegation.delegatee_label')} hint={t('delegation.delegatee_hint')}>
          <select required value={delegateeId} onChange={(event) => setDelegateeId(event.target.value)} className={INPUT_CLASS}>
            <option value="">{t('delegation.choose_user')}</option>
            {users.filter((user) => user.role !== 'admin').map((user) => <option key={user.id} value={user.id}>{user.display_name || user.username} (@{user.username})</option>)}
          </select>
        </Field>
        <div className="space-y-2">
          <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('delegation.allowed_roles_label')}</p>
          <CheckList
            label={t('delegation.allowed_roles_label')}
            items={roles.filter((role) => !(role.is_system_role && role.name === 'admin')).map((role) => ({ id: role.id, label: role.name, detail: roleDescription(role, t) }))}
            selected={roleIds}
            onToggle={(id) => setRoleIds((current) => toggled(current, id))}
            emptyText={t('roles.no_roles')}
          />
          <p className="text-sm text-gray-600 dark:text-gray-300">{t('delegation.allowed_roles_hint')}</p>
        </div>
        <ServerScopeField
          label={t('delegation.allowed_servers_label')}
          servers={servers}
          all={allServers}
          onAllChange={setAllServers}
          selected={serverIds}
          onToggle={(id) => setServerIds((current) => toggled(current, id))}
          emptyWarning={t('delegation.no_servers_warning')}
        />
        <Switch checked={active} onChange={setActive} label={t('delegation.is_active_label')} description={t('delegation.is_active_desc')} />
        <AdvancedSection contents={[t('delegation.max_level_label'), t('delegation.expires_at_label'), t('delegation.allowed_permissions_label')]}>
          <Field label={t('delegation.max_level_label')} hint={t('delegation.max_level_hint')}>
            <NumberInput value={maxLevel} min={1} max={100} fallback={100} onCommit={setMaxLevel} />
          </Field>
          <Field label={t('delegation.expires_at_label')} hint={t('delegation.expires_at_hint')}>
            <input type="datetime-local" value={expiresAt} onChange={(event) => setExpiresAt(event.target.value)} className={INPUT_CLASS} />
          </Field>
          <div className="space-y-2">
            <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('delegation.allowed_permissions_label')}</p>
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('delegation.allowed_permissions_hint')}</p>
            <PermissionPicker
              permissions={permissions}
              selected={keys}
              onChange={(changed, checked) => setKeys((current) => {
                const next = new Set(current)
                for (const key of changed) next[checked ? 'add' : 'delete'](key)
                return next
              })}
            />
          </div>
        </AdvancedSection>
      </form>
    </Dialog>
  )
}
