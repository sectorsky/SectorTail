'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editor for a set of backup settings: how many to keep, what to save, where to copy it, and extra steps.
 * JA: バックアップの設定を編集するダイアログ。何回分残すか、何を保存するか、どこへコピーするか、前後の処理を決める。
 */
import { useId } from 'react'
import { Cloud, FolderTree, Save, Settings, SlidersHorizontal } from 'lucide-react'
import BackupLocationTab from '@/components/backup/BackupLocationTab'
import BackupPathTree from '@/components/backup/BackupPathTree'
import BackupProfileAdvancedTab from '@/components/backup/BackupProfileAdvancedTab'
import BackupProfileBasicTab from '@/components/backup/BackupProfileBasicTab'
import ChoiceCard from '@/components/ui/ChoiceCard'
import Dialog from '@/components/ui/Dialog'
import SectionNav from '@/components/ui/SectionNav'
import { useI18n } from '@/contexts/I18nContext'
import { useBackupProfileForm, type BackupModalTab } from '@/hooks/useBackupProfileForm'
import type { BackupProfile } from '@/types'

interface Props {
  serverId: string
  profile?: BackupProfile | null
  serverType?: string
  /** EN: Receives the settings and the IDs of connections to delete at once. JA: 設定と、今すぐ消す接続情報の ID を受け取る。 */
  onSave: (data: any, forgetConnections: string[]) => void
  onClose: () => void
}

export default function BackupProfileModal({ serverId, profile, serverType, onSave, onClose }: Props) {
  const { t } = useI18n()
  const formId = useId()
  const form = useBackupProfileForm({ serverId, profile, isBedrock: serverType === 'bedrock', onSave })

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      size="lg"
      title={t(profile ? 'backup.edit_profile' : 'backup.create_profile')}
      footer={(
        <>
          <button type="button" onClick={onClose} className="btn-plain min-h-12 flex-1 px-5 text-base">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={form.passwordMismatch} className="btn-puffy inline-flex min-h-12 flex-1 items-center justify-center gap-2 px-5 text-base disabled:opacity-50">
            <Save size={18} aria-hidden="true" /> {t('common.save')}
          </button>
        </>
      )}
    >
      <form id={formId} onSubmit={form.submit} className="min-h-[24rem] space-y-5">
        <SectionNav
          fit="small"
          label={t('backup.settings_title')}
          active={form.tab}
          onSelect={(key) => form.setTab(key as BackupModalTab)}
          items={[
            { key: 'basic', label: t('backup.tab_basic'), icon: Settings },
            { key: 'target', label: t('backup.tab_target'), icon: FolderTree },
            { key: 'storage', label: t('backup.tab_storage'), icon: Cloud },
            { key: 'advanced', label: t('backup.tab_advanced'), icon: SlidersHorizontal },
          ]}
        />
        {form.tab === 'basic' && <BackupProfileBasicTab form={form} />}
        {form.tab === 'target' && (
          <div className="space-y-4">
            <div role="radiogroup" aria-label={t('backup.target_mode_label')} className="grid gap-2.5 sm:grid-cols-2">
              {(['include', 'exclude'] as const).map((mode) => (
                <ChoiceCard key={mode} selected={form.targetMode === mode} onSelect={() => form.setTargetMode(mode)} title={t(`backup.target_mode_${mode}`)} description={t(`backup.target_empty_full_backup_${mode}`)} />
              ))}
            </div>
            <BackupPathTree serverId={serverId} mode={form.targetMode} selected={form.currentSelected} onChange={form.onCurrentChange} />
          </div>
        )}
        {form.tab === 'storage' && <BackupLocationTab form={form} serverId={serverId} profile={profile ?? null} />}
        {form.tab === 'advanced' && <BackupProfileAdvancedTab form={form} hasSavedPassword={Boolean(profile?.has_encryption_password)} />}
      </form>
    </Dialog>
  )
}
