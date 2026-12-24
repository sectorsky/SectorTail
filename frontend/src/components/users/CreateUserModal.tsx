'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Adds an account. Name, password, and role are enough; the rest has working defaults.
 * JA: アカウントを追加する。名前・パスワード・ロールだけで作れ、ほかは初期値のままで動く。
 */
import { useEffect, useId, useMemo, useState, type FormEvent } from 'react'
import toast from 'react-hot-toast'
import LoadingSpinner from '@/components/LoadingSpinner'
import PermissionResultList from '@/components/rbac/PermissionResultList'
import { roleDescription } from '@/components/rbac/roleDescription'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CheckList from '@/components/ui/CheckList'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { roleApi, userApi } from '@/lib/api'
import { toggled } from '@/lib/toggleSet'
import { extractErrorMessage } from '@/lib/utils'
import type { Role } from '@/types'

export default function CreateUserModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const { t, lang, availableLanguages } = useI18n()
  const { hasPermission } = useAuth()
  const formId = useId()
  const canReadRoles = hasPermission('role.read')
  const [form, setForm] = useState({ username: '', password: '', display_name: '', role: 'user', language_preference: lang, permission_level: 100 })
  const [roles, setRoles] = useState<Role[] | null>(canReadRoles ? null : [])
  const [roleIds, setRoleIds] = useState<Set<string>>(new Set())
  const [submitting, setSubmitting] = useState(false)
  const isAdmin = form.role === 'admin'

  useEffect(() => {
    if (!canReadRoles) return
    let active = true
    roleApi.list().then(({ data }) => { if (active) setRoles(data) }).catch(() => { if (active) setRoles([]) })
    return () => { active = false }
  }, [canReadRoles])

  const preview = useMemo(
    () => [...new Set((roles ?? []).filter((role) => roleIds.has(role.id)).flatMap((role) => role.permissions ?? []))].sort().map((key) => ({ key, allowed: true, source: 'role' })),
    [roleIds, roles],
  )

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    try {
      await userApi.create({ ...form, permission_level: Number(form.permission_level), ...(roleIds.size > 0 && { role_ids: [...roleIds] }) })
      toast.success(t('users.create_success'))
      onCreated()
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('users.create_error'), t))
    } finally {
      setSubmitting(false)
    }
  }
  const text = (key: 'username' | 'display_name' | 'password') => ({ value: form[key], onChange: (event: { target: { value: string } }) => setForm({ ...form, [key]: event.target.value }), className: INPUT_CLASS })

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      title={t('users.add_modal_title')}
      footer={(
        <>
          <button type="button" onClick={onClose} disabled={submitting} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={submitting} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t(submitting ? 'common.creating' : 'users.create_btn')}</button>
        </>
      )}
    >
      <form id={formId} onSubmit={submit} className="space-y-5">
        <Field label={t('users.username')} hint={t('users.username_hint')}><input required autoComplete="off" {...text('username')} /></Field>
        <Field label={t('users.password')} hint={t('users.password_rules_hint')}><input required type="password" autoComplete="new-password" {...text('password')} /></Field>
        <Field label={t('users.display_name')} hint={t('users.display_name_hint')}><input {...text('display_name')} /></Field>
        <Field label={t('users.account_type')} hint={t(isAdmin ? 'users.account_type_hint_admin' : 'users.account_type_hint_user')}>
          <select value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })} className={INPUT_CLASS}>
            <option value="user">{t('users.account_type_user')}</option>
            <option value="admin">{t('users.account_type_admin')}</option>
          </select>
        </Field>
        {!isAdmin && (
          <div className="space-y-2">
            <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('users.roles_section_label')}</p>
            {!roles ? <LoadingSpinner size="sm" className="py-3" /> : <CheckList label={t('users.roles_section_label')} items={roles.map((role) => ({ id: role.id, label: role.name, detail: roleDescription(role, t) }))} selected={roleIds} onToggle={(id) => setRoleIds((current) => toggled(current, id))} emptyText={t('roles.no_roles')} />}
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('users.roles_section_hint')}</p>
          </div>
        )}
        <AdvancedSection contents={[t('language.language'), t('users.permission_level'), t('users.what_they_can_do')]}>
          <Field label={t('language.language')}>
            <select value={form.language_preference} onChange={(event) => setForm({ ...form, language_preference: event.target.value })} className={INPUT_CLASS}>
              {availableLanguages.map((item) => <option key={item.code} value={item.code}>{item.label}</option>)}
            </select>
          </Field>
          <Field label={t('users.permission_level')} hint={t(isAdmin ? 'users.permission_admin' : 'users.permission_hint')}>
            <NumberInput value={form.permission_level} min={1} max={100} fallback={100} disabled={isAdmin} onCommit={(value) => setForm((current) => ({ ...current, permission_level: value }))} />
          </Field>
          <div className="space-y-2">
            <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('users.what_they_can_do')}</p>
            {isAdmin || preview.length === 0
              ? <p className="text-sm text-gray-600 dark:text-gray-300">{t(isAdmin ? 'users.admin_can_all' : 'users.choose_role_for_preview')}</p>
              : <PermissionResultList results={preview} className="max-h-96" />}
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('users.grants_after_create')}</p>
          </div>
        </AdvancedSection>
      </form>
    </Dialog>
  )
}
