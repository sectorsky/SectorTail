'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Atomic multi-tab group editor modal supporting basic metadata, members, roles, and individual grants.
 * JA: 基本情報・メンバー・ロール・個別権限を単一トランザクションとして編集保存できるグループ編集モーダル。
 */
import { useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import GroupMembersRolesTab from '@/components/groups/GroupMembersRolesTab'
import GroupGrantsTab from '@/components/groups/GroupGrantsTab'
import { useGroupEditForm } from '@/components/groups/useGroupEditForm'
import type { Group, Permission, Role, User } from '@/types'

export type GroupTab = 'basic' | 'members' | 'roles' | 'grants'

interface ServerOption {
  id: string
  name: string
  display_name?: string
}

interface GroupEditModalProps {
  group: Group | null
  users: User[]
  roles: Role[]
  permMaster: Permission[]
  servers: ServerOption[]
  activeTab: GroupTab
  setActiveTab: (t: GroupTab) => void
  canUpdate: boolean
  canManageMembers: boolean
  canGrant: boolean
  onClose: () => void
  onSaved: () => void
}

const INPUT_CLS =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
  'dark:bg-dream-surface dark:text-white font-semibold focus:outline-none disabled:opacity-50'

/**
 * EN: Renders 4-tab group creation/edit dialog with unsaved-changes confirmation and batched submission.
 * JA: 未保存変更の確認モーダルと一括保存を備えた 4 タブ式グループ編集ダイアログを描画。
 */
export default function GroupEditModal({
  group,
  users,
  roles,
  permMaster,
  servers,
  activeTab,
  setActiveTab,
  canUpdate,
  canManageMembers,
  canGrant,
  onClose,
  onSaved,
}: GroupEditModalProps) {
  const { t } = useI18n()
  const [removeGrantTarget, setRemoveGrantTarget] = useState<string | null>(null)
  const [discardConfirmOpen, setDiscardConfirmOpen] = useState(false)

  const form = useGroupEditForm({ group, roles, canUpdate, onSaved })
  const canEditGrants = form.isCreateMode || canGrant
  const canEditMembers = form.isCreateMode || canManageMembers
  const canEditRoles = form.isCreateMode || canGrant

  const serverNameMap = useMemo(() => {
    const m: Record<string, string> = {}
    for (const s of servers) m[s.id] = s.display_name || s.name || s.id
    return m
  }, [servers])

  const handleRequestClose = () => {
    if (form.dirty) {
      setDiscardConfirmOpen(true)
      return
    }
    onClose()
  }

  const tabs: { key: GroupTab; label: string }[] = [
    { key: 'basic', label: t('groups.tab_basic') },
    { key: 'members', label: t('groups.tab_members') },
    { key: 'roles', label: t('groups.tab_roles') },
    { key: 'grants', label: t('groups.tab_grants') },
  ]

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && handleRequestClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-2xl p-6 relative max-h-[90vh] flex flex-col"
      >
        <button
          type="button"
          onClick={handleRequestClose}
          className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"
          aria-label={t('common.cancel')}
        >
          <X size={18} />
        </button>

        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-3 flex-shrink-0 pr-8">
          {group ? t('groups.edit_modal_title') : t('groups.create_modal_title')}
        </h2>

        <div className="flex flex-wrap gap-1 mb-4 flex-shrink-0 border-b border-pastel-blue/20 dark:border-dream-border">
          {tabs.map(tab => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={`px-4 py-2 text-sm font-bold rounded-t-xl transition-colors ${
                activeTab === tab.key
                  ? 'bg-pastel-blue/20 dark:bg-dream-surface text-gray-800 dark:text-white border-b-2 border-pastel-blue'
                  : 'text-gray-400 hover:text-gray-600 dark:hover:text-gray-300'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <form onSubmit={form.submitAll} className="flex-1 flex flex-col min-h-0">
          <div className={`overflow-y-auto flex-1 pr-1 pb-1 ${activeTab === 'basic' ? '' : 'hidden'}`}>
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">
                  {t('groups.name')}
                </label>
                <input
                  type="text"
                  required
                  minLength={1}
                  maxLength={64}
                  value={form.name}
                  disabled={!form.canEditBasic}
                  onChange={e => form.setName(e.target.value)}
                  className={`${INPUT_CLS} disabled:opacity-60`}
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-gray-500 dark:text-gray-300 mb-1">
                  {t('groups.description_field')}
                </label>
                <input
                  type="text"
                  maxLength={256}
                  value={form.description}
                  disabled={!form.canEditBasic}
                  onChange={e => form.setDescription(e.target.value)}
                  className={`${INPUT_CLS} disabled:opacity-60`}
                />
              </div>
            </div>
          </div>

          <GroupMembersRolesTab
            activeTab={activeTab}
            isCreateMode={form.isCreateMode}
            users={users}
            roles={roles}
            permMaster={permMaster}
            selectedMembers={form.selectedMembers}
            setSelectedMembers={form.setSelectedMembers}
            selectedRoles={form.selectedRoles}
            setSelectedRoles={form.setSelectedRoles}
            canEditMembers={canEditMembers}
            canEditRoles={canEditRoles}
          />

          <GroupGrantsTab
            visible={activeTab === 'grants'}
            isCreateMode={form.isCreateMode}
            canEditGrants={canEditGrants}
            submitting={form.submitting}
            permMaster={permMaster}
            servers={servers}
            serverNameMap={serverNameMap}
            visibleGrants={form.visibleGrants}
            pendingAdds={form.pendingAdds}
            effectivePreview={form.effectivePreview}
            onStageAdd={form.stageAdd}
            onRequestStageRemove={grantId => setRemoveGrantTarget(grantId)}
            onUnstageAdd={form.unstageAdd}
          />

          <div className="pt-3 mt-2 flex-shrink-0 border-t border-pastel-blue/20 dark:border-dream-border flex gap-2">
            <button
              type="button"
              onClick={handleRequestClose}
              disabled={form.submitting}
              className="flex-1 py-3 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border text-gray-600 dark:text-gray-300 font-black hover:bg-pastel-blue/10 dark:hover:bg-dream-surface disabled:opacity-60"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={form.submitting || !form.name}
              className="flex-1 btn-puffy py-3 text-gray-700 font-black disabled:opacity-60"
            >
              {form.submitting ? t('common.saving') : t('groups.save_btn')}
            </button>
          </div>
        </form>
      </motion.div>

      <ConfirmActionModal
        open={Boolean(removeGrantTarget)}
        title={t('common.delete')}
        description={t('groups.grant_delete_confirm')}
        confirmLabel={t('common.delete')}
        tone="danger"
        zIndexClass="z-[60]"
        onConfirm={() => {
          if (removeGrantTarget) form.markDelete(removeGrantTarget)
          setRemoveGrantTarget(null)
        }}
        onCancel={() => setRemoveGrantTarget(null)}
      />

      <ConfirmActionModal
        open={discardConfirmOpen}
        title={t('common.discard_title')}
        description={t('common.discard_confirm')}
        confirmLabel={t('common.discard_btn')}
        tone="warning"
        zIndexClass="z-[60]"
        onConfirm={() => {
          setDiscardConfirmOpen(false)
          onClose()
        }}
        onCancel={() => setDiscardConfirmOpen(false)}
      />
    </motion.div>
  )
}
