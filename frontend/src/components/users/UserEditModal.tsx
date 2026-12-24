'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Edits an account. Only values that changed are sent, and individual permissions are saved first so a failure there
 *     leaves the dialog open with everything still in place.
 * JA: アカウントを編集する。変えた値だけを送信する。個別の権限を先に保存し、失敗した場合は入力を残したまま
 *     ダイアログを開いておく。
 */
import { useEffect, useId, useState, type FormEvent } from 'react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import GrantEditor from '@/components/rbac/GrantEditor'
import PermissionResultList from '@/components/rbac/PermissionResultList'
import { roleDescription } from '@/components/rbac/roleDescription'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CheckList from '@/components/ui/CheckList'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS, NumberInput } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import UserMfaPanel from '@/components/users/UserMfaPanel'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useUserGrants } from '@/hooks/useUserGrants'
import { roleApi, userApi } from '@/lib/api'
import { sameSet, toggled } from '@/lib/toggleSet'
import { extractErrorMessage } from '@/lib/utils'
import type { Role, User } from '@/types'

export default function UserEditModal({ user, onClose, onSaved }: { user: User; onClose: () => void; onSaved: () => void }) {
  const { t, availableLanguages } = useI18n()
  const { hasPermission } = useAuth()
  const formId = useId()
  const canReadRoles = hasPermission('role.read')
  const initial = {
    display_name: user.display_name || '',
    role: user.role as string,
    is_active: user.is_active,
    permission_level: user.permission_level ?? 100,
    language_preference: user.language_preference || 'en_US',
  }
  const [form, setForm] = useState(initial)
  const [password, setPassword] = useState('')
  const [roles, setRoles] = useState<Role[] | null>(canReadRoles ? null : [])
  const [roleIds, setRoleIds] = useState<Set<string>>(new Set((user.roles || []).map((role) => role.id)))
  const [submitting, setSubmitting] = useState(false)
  const [confirmDiscard, setConfirmDiscard] = useState(false)
  const isAdmin = form.role === 'admin'
  const grants = useUserGrants(user.id, isAdmin)
  const canSeeMfa = hasPermission('mfa.policy.change') || hasPermission('mfa.force_reset')

  useEffect(() => {
    if (!canReadRoles) return
    let active = true
    Promise.all([roleApi.list(), userApi.getRoles(user.id)])
      .then(([all, own]) => {
        if (!active) return
        setRoles(all.data)
        setRoleIds(new Set((own.data as { id: string }[]).map((role) => role.id)))
      })
      .catch(() => { if (active) setRoles([]) })
    return () => { active = false }
  }, [canReadRoles, user.id])

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setSubmitting(true)
    const payload: Record<string, unknown> = {}
    for (const key of ['display_name', 'role', 'is_active', 'permission_level', 'language_preference'] as const) {
      if (form[key] !== initial[key] && !(key === 'permission_level' && isAdmin)) payload[key] = form[key]
    }
    if (password) payload.password = password
    try {
      if (!(await grants.persist())) return
      if (Object.keys(payload).length > 0) await userApi.update(user.id, payload)
      // EN: Administrators hold every permission, so their roles are left alone.
      // JA: 管理者は常にすべての権限を持つため、ロールは変更しない。
      if (!isAdmin && !sameSet(roleIds, new Set((user.roles || []).map((role) => role.id)))) await userApi.assignRoles(user.id, [...roleIds])
      toast.success(t('users.update_success'))
      onSaved()
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('users.update_error'), t))
    } finally {
      setSubmitting(false)
    }
  }
  const close = () => (grants.dirty ? setConfirmDiscard(true) : onClose())

  return (
    <>
      <Dialog
        open
        onClose={close}
        closeOnBackdrop={false}
        title={t('users.edit_modal_title')}
        description={`@${user.username}`}
        footer={(
          <>
            <button type="button" onClick={close} disabled={submitting} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
            <button type="submit" form={formId} disabled={submitting} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t(submitting ? 'common.saving' : 'users.save_btn')}</button>
          </>
        )}
      >
        <form id={formId} onSubmit={submit} className="space-y-5">
          <Field label={t('users.display_name')}>
            <input value={form.display_name} onChange={(event) => setForm({ ...form, display_name: event.target.value })} className={INPUT_CLASS} />
          </Field>
          <Switch checked={form.is_active} onChange={(checked) => setForm({ ...form, is_active: checked })} label={t('users.can_sign_in')} description={t('users.can_sign_in_desc')} />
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
          <AdvancedSection title={t('users.new_password')} contents={[t('users.new_password_desc')]}>
            <Field label={t('users.new_password')} hint={t('users.password_rules_hint')}>
              <input type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} className={INPUT_CLASS} />
            </Field>
          </AdvancedSection>
          <AdvancedSection title={t('grants.title')} contents={[t('grants.user_desc'), t('users.what_they_can_do')]}>
            {isAdmin ? <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('users.admin_can_all')}</p> : !grants.loaded ? <LoadingSpinner size="sm" className="py-4" /> : (
              <>
                <p className="text-sm text-gray-600 dark:text-gray-300">{t('grants.saved_together')}</p>
                <GrantEditor {...grants.editor} canManage={hasPermission('user.update')} />
                <div className="space-y-2">
                  <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('users.what_they_can_do')}</p>
                  <PermissionResultList results={grants.results} className="max-h-96" />
                </div>
              </>
            )}
          </AdvancedSection>
          {canSeeMfa && (
            <AdvancedSection title={t('mfa.manage_title')} contents={[t('mfa.policy'), t('mfa.force_reset_btn')]}>
              <UserMfaPanel user={user} />
            </AdvancedSection>
          )}
          <AdvancedSection contents={[t('users.permission_level'), t('language.language')]}>
            <Field label={t('users.permission_level')} hint={t(isAdmin ? 'users.permission_admin' : 'users.permission_hint')}>
              <NumberInput value={form.permission_level} min={1} max={100} fallback={100} disabled={isAdmin} onCommit={(value) => setForm((current) => ({ ...current, permission_level: value }))} />
            </Field>
            <Field label={t('language.language')}>
              <select value={form.language_preference} onChange={(event) => setForm({ ...form, language_preference: event.target.value })} className={INPUT_CLASS}>
                {availableLanguages.map((item) => <option key={item.code} value={item.code}>{item.label}</option>)}
              </select>
            </Field>
          </AdvancedSection>
        </form>
      </Dialog>
      <ConfirmActionModal
        open={confirmDiscard}
        title={t('common.discard_title')}
        description={t('common.discard_confirm')}
        confirmLabel={t('common.discard_btn')}
        tone="warning"
        zIndexClass="z-[60]"
        onConfirm={onClose}
        onCancel={() => setConfirmDiscard(false)}
      />
    </>
  )
}
