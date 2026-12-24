'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Creates or edits a role: a name, what it can do, and on which servers. A new role can start from a ready-made set.
 * JA: ロールを作成・編集する。名前、できること、対象のサーバーを決める。新しいロールは、用意した組み合わせから始められる。
 */
import { useEffect, useId, useState, type FormEvent } from 'react'
import { Lock } from 'lucide-react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import type { ServerOption } from '@/components/rbac/grantTypes'
import PermissionPicker from '@/components/rbac/PermissionPicker'
import ServerScopeField from '@/components/rbac/ServerScopeField'
import { ROLE_PRESETS, type RolePreset } from '@/components/rbac/rolePresets'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { roleApi, serverScopeApi } from '@/lib/api'
import { sameSet, toggled } from '@/lib/toggleSet'
import { extractErrorMessage } from '@/lib/utils'
import type { Permission, Role, ServerScope } from '@/types'

interface Scope {
  all: boolean
  ids: Set<string>
}

export interface RoleCloneDraft {
  name: string
  description: string
  permissions: string[]
  server_scope?: { allow_all: boolean; server_ids: string[] }
}

interface RoleEditModalProps {
  role?: Role
  clone?: RoleCloneDraft
  servers: ServerOption[]
  onClose: () => void
  onSaved: () => void
}

const toScope = (scope?: { allow_all?: boolean; server_ids?: string[] } | null): Scope => ({ all: Boolean(scope?.allow_all), ids: new Set(scope?.server_ids ?? []) })

export default function RoleEditModal({ role, clone, servers, onClose, onSaved }: RoleEditModalProps) {
  const { t } = useI18n()
  const formId = useId()
  const [name, setName] = useState(role?.name ?? clone?.name ?? '')
  const [description, setDescription] = useState(role?.description ?? clone?.description ?? '')
  const [selected, setSelected] = useState<Set<string>>(() => new Set(role?.permissions ?? clone?.permissions ?? []))
  const [preset, setPreset] = useState<RolePreset['id'] | null>(null)
  const [permissions, setPermissions] = useState<Permission[] | null>(null)
  // EN: A new role covers every server by default. JA: 新しいロールは、初期状態ですべてのサーバーを対象にする。
  const [scope, setScope] = useState<Scope | null>(role ? null : toScope(clone?.server_scope ?? { allow_all: true }))
  const [savedScope, setSavedScope] = useState<Scope | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const isSystem = Boolean(role?.is_system_role)
  const isSystemAdmin = isSystem && role?.name === 'admin'

  useEffect(() => {
    let active = true
    roleApi.permissions().then(({ data }) => { if (active) setPermissions(data) }).catch(() => { if (active) setPermissions([]) })
    if (role) {
      serverScopeApi.getRoleScope(role.id)
        .then(({ data }) => {
          if (!active) return
          setSavedScope(toScope(data as ServerScope))
          setScope(toScope(data as ServerScope))
        })
        .catch((err) => toast.error(extractErrorMessage(err, t('server_scope.load_error'), t)))
    }
    return () => { active = false }
  }, [role, t])

  const applyPreset = (next: RolePreset) => {
    setPreset(next.id)
    setSelected(new Set(next.permissions))
    const presetText = (current: string, key: 'labelKey' | 'descriptionKey') =>
      !current.trim() || ROLE_PRESETS.some((item) => t(item[key]) === current) ? t(next[key]) : current
    setName((current) => presetText(current, 'labelKey'))
    setDescription((current) => presetText(current, 'descriptionKey'))
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    const scopePayload = scope && { allow_all: scope.all, server_ids: scope.all ? [] : [...scope.ids] }
    try {
      if (!role) {
        await roleApi.create({ name, description, permission_keys: [...selected], ...(scopePayload && { server_scope: scopePayload }) })
        toast.success(t('roles.create_success'))
      } else {
        await roleApi.update(role.id, { description, ...(!isSystem && { name }), ...(!isSystemAdmin && { permission_keys: [...selected] }) })
        const scopeChanged = scope && savedScope && (scope.all !== savedScope.all || !sameSet(scope.ids, savedScope.ids))
        if (!isSystemAdmin && scopePayload && scopeChanged) await serverScopeApi.setRoleScope(role.id, scopePayload)
        toast.success(t('roles.update_success'))
      }
      onSaved()
    } catch (err) {
      toast.error(extractErrorMessage(err, t(role ? 'roles.update_error' : 'roles.create_error'), t))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      title={t(role ? 'roles.edit_modal_title' : 'roles.create_modal_title')}
      footer={(
        <>
          <button type="button" onClick={onClose} disabled={submitting} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={submitting} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t(submitting ? 'common.saving' : 'roles.save_btn')}</button>
        </>
      )}
    >
      <form id={formId} onSubmit={submit} className="space-y-6">
        {isSystem && (
          <p className="flex items-start gap-2 rounded-2xl bg-amber-50 px-4 py-3 text-sm font-bold text-amber-900 dark:bg-amber-900/20 dark:text-amber-100">
            <Lock size={17} aria-hidden="true" className="mt-0.5 shrink-0" /> {t(isSystemAdmin ? 'roles.admin_role_locked_hint' : 'roles.system_role_hint')}
          </p>
        )}
        {!role && !clone && (
          <div role="radiogroup" aria-label={t('roles.presets_title')} className="space-y-2.5">
            <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('roles.presets_title')}</p>
            <div className="grid gap-2.5 sm:grid-cols-2">
              {ROLE_PRESETS.map((item) => (
                <ChoiceCard key={item.id} selected={preset === item.id} onSelect={() => applyPreset(item)} title={t(item.labelKey)} description={t(item.descriptionKey)} />
              ))}
            </div>
          </div>
        )}
        <Field label={t('roles.name')}>
          <input required minLength={1} maxLength={64} value={name} onChange={(event) => setName(event.target.value)} disabled={isSystem} className={INPUT_CLASS} />
        </Field>
        <Field label={t('roles.description')}>
          <input maxLength={256} value={description} onChange={(event) => setDescription(event.target.value)} className={INPUT_CLASS} />
        </Field>
        {!isSystemAdmin && scope && (
          <ServerScopeField
            label={t('server_scope.role_title')}
            hint={t('server_scope.role_hint')}
            servers={servers}
            all={scope.all}
            onAllChange={(all) => setScope({ ...scope, all })}
            selected={scope.ids}
            onToggle={(id) => setScope({ ...scope, ids: toggled(scope.ids, id) })}
            emptyWarning={t('server_scope.empty_hint')}
          />
        )}
        <div className="space-y-2">
          <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('roles.permissions')}</p>
          {!permissions ? <LoadingSpinner size="sm" className="py-4" /> : permissions.length === 0 ? (
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('roles.no_permission_master')}</p>
          ) : (
            <PermissionPicker
              permissions={permissions}
              selected={selected}
              allLocked={isSystemAdmin}
              onChange={(keys, checked) => setSelected((current) => {
                const next = new Set(current)
                for (const key of keys) next[checked ? 'add' : 'delete'](key)
                return next
              })}
            />
          )}
        </div>
      </form>
    </Dialog>
  )
}
