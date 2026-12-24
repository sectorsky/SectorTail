'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Creates or edits a group: who is in it, and which roles everyone in it gets.
 * JA: グループを作成・編集する。だれが入るかと、全員に付けるロールを決める。
 */
import { useId, useState } from 'react'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useGroupEditForm } from '@/components/groups/useGroupEditForm'
import GrantEditor from '@/components/rbac/GrantEditor'
import type { ServerOption } from '@/components/rbac/grantTypes'
import PermissionResultList from '@/components/rbac/PermissionResultList'
import { roleDescription } from '@/components/rbac/roleDescription'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CheckList from '@/components/ui/CheckList'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import type { Group, Permission, Role, User } from '@/types'

interface GroupEditModalProps {
  group: Group | null
  users: User[]
  roles: Role[]
  permissions: Permission[]
  servers: ServerOption[]
  canUpdate: boolean
  canManageMembers: boolean
  canGrant: boolean
  onClose: () => void
  onSaved: () => void
}

export default function GroupEditModal({ group, users, roles, permissions, servers, canUpdate, canManageMembers, canGrant, onClose, onSaved }: GroupEditModalProps) {
  const { t } = useI18n()
  const formId = useId()
  const [confirmDiscard, setConfirmDiscard] = useState(false)
  const form = useGroupEditForm({ group, roles, canUpdate, onSaved })
  const canEdit = { basic: !group || canUpdate, members: !group || canManageMembers, grants: !group || canGrant }
  const close = () => (form.dirty ? setConfirmDiscard(true) : onClose())

  return (
    <>
      <Dialog
        open
        onClose={close}
        closeOnBackdrop={false}
        title={t(group ? 'groups.edit_modal_title' : 'groups.create_modal_title')}
        footer={(
          <>
            <button type="button" onClick={close} disabled={form.submitting} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
            <button type="submit" form={formId} disabled={form.submitting || !form.name.trim()} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t(form.submitting ? 'common.saving' : 'groups.save_btn')}</button>
          </>
        )}
      >
        <form id={formId} onSubmit={form.submit} className="space-y-6">
          <Field label={t('groups.name')}>
            <input required minLength={1} maxLength={64} value={form.name} disabled={!canEdit.basic} onChange={(event) => form.setName(event.target.value)} className={INPUT_CLASS} />
          </Field>
          <Field label={t('groups.description_field')}>
            <input maxLength={256} value={form.description} disabled={!canEdit.basic} onChange={(event) => form.setDescription(event.target.value)} className={INPUT_CLASS} />
          </Field>
          <div className="space-y-2">
            <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('groups.members')}</p>
            <CheckList
              label={t('groups.members')}
              items={users.map((user) => ({ id: user.id, label: user.display_name || user.username, detail: `@${user.username}` }))}
              selected={form.members}
              onToggle={form.toggleMember}
              emptyText={t('groups.no_members')}
              disabled={!canEdit.members}
            />
          </div>
          <div className="space-y-2">
            <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('groups.roles')}</p>
            <CheckList
              label={t('groups.roles')}
              items={roles.map((role) => ({ id: role.id, label: role.name, detail: roleDescription(role, t), disabled: role.is_system_role && role.name === 'admin' }))}
              selected={form.roleIds}
              onToggle={form.toggleRole}
              emptyText={t('roles.no_roles')}
              disabled={!canEdit.grants}
            />
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('groups.roles_hint')}</p>
          </div>
          <AdvancedSection title={t('grants.title')} contents={[t('grants.group_desc'), t('groups.what_they_can_do')]}>
            <p className="text-sm text-gray-600 dark:text-gray-300">{t('grants.saved_together')}</p>
            <GrantEditor permissions={permissions} servers={servers} canManage={canEdit.grants} {...form.grants} />
            <div className="space-y-2">
              <p className="text-sm font-bold text-gray-700 dark:text-gray-100">{t('groups.what_they_can_do')}</p>
              <PermissionResultList results={form.results.map((item) => ({ ...item, description: permissions.find((entry) => entry.key === item.key)?.description }))} className="max-h-96" />
            </div>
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
