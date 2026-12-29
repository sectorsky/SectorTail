'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Backup page (/servers/[id]/backup): whether the server is protected, saved backups, and the settings behind them.
 * JA: バックアップ画面 (/servers/[id]/backup)。守られているか、保存したもの、その設定の順に並べる。
 */
import { useState } from 'react'
import { useParams } from 'next/navigation'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { BackupDeleteModal, DecryptDownloadModal } from '@/components/backup/BackupActionModals'
import BackupHistorySection from '@/components/backup/BackupHistorySection'
import BackupProfileModal from '@/components/backup/BackupProfileModal'
import BackupProfilesSection from '@/components/backup/BackupProfilesSection'
import BackupRunProfileModal from '@/components/backup/BackupRunProfileModal'
import BackupStatusCard from '@/components/backup/BackupStatusCard'
import ConnectionLossModal from '@/components/backup/ConnectionLossModal'
import InterruptedRestoreNotice from '@/components/backup/InterruptedRestoreNotice'
import RestoreModal from '@/components/backup/RestoreModal'
import RetainedConnectionsSection from '@/components/backup/RetainedConnectionsSection'
import AppLayout from '@/components/layout/AppLayout'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { useBackupActions } from '@/hooks/useBackupActions'
import { useBackupHistory, useResolveProfileName } from '@/hooks/useBackupHistory'
import { useServerList } from '@/hooks/useServerList'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'
import { createBasicBackupProfile } from '@/lib/autoBackup'
import { PERM } from '@/lib/permissions'
import type { Backup, BackupProfile } from '@/types'

type OpenDialog =
  | { kind: 'choose_profile' }
  | { kind: 'edit_profile'; profile: BackupProfile | null }
  | { kind: 'delete_profile'; profile: BackupProfile }
  | { kind: 'restore' | 'download' | 'delete' | 'discard'; backup: Backup }

/** EN: What can no longer be done with saved backups once their settings are gone. JA: 設定を消すと、保存済みのバックアップでできなくなること。 */
function lossesOf(profile: BackupProfile): string[] {
  return [
    ...(profile.has_encryption_password ? ['backup.delete_profile_password'] : []),
    ...(profile.keep_local !== false && (profile.storage_targets || '[]') !== '[]' ? ['backup.delete_profile_copies'] : []),
  ]
}

export default function BackupPage() {
  const { t } = useI18n()
  const serverId = useParams().id as string
  const { title } = useServerPageTitle(serverId, 'backup.management_title')
  const resolveProfileName = useResolveProfileName()
  const { hasServerPermission } = useAuth()
  const canCreate = hasServerPermission(PERM.BACKUP_CREATE, serverId)
  const canRestore = hasServerPermission(PERM.BACKUP_RESTORE, serverId)
  const canDelete = hasServerPermission(PERM.BACKUP_DELETE, serverId)

  const { profiles, backups, loading, load, startPolling } = useBackupHistory(serverId)
  const server = useServerList().servers.find((item) => item.id === serverId)
  const actions = useBackupActions({ serverId, reload: () => load(false), startPolling })
  const [dialog, setDialog] = useState<OpenDialog | null>(null)
  const close = () => setDialog(null)
  const closeIf = (done: boolean) => { if (done) close() }

  const saveNow = () => {
    if (profiles.length > 1) setDialog({ kind: 'choose_profile' })
    else void actions.run(async () => (profiles[0] ?? (await createBasicBackupProfile(serverId, t))).id)
  }

  return (
    <AppLayout requiredPermission="server.backup.read" title={title} maxWidth="standard">
      <div className="space-y-6">
        <InterruptedRestoreNotice serverId={serverId} backups={backups} canRestore={canRestore} onRestore={(backup) => setDialog({ kind: 'restore', backup })} />
        <BackupStatusCard
          serverId={serverId}
          serverType={server?.server_type}
          latest={backups.find((backup) => !backup.status || backup.status === 'done')}
          loading={loading}
          canCreate={canCreate}
          saving={actions.busy === 'run'}
          onSaveNow={saveNow}
        />
        <BackupHistorySection
          loading={loading}
          backups={backups}
          profiles={profiles}
          resolveProfileName={resolveProfileName}
          canCreate={canCreate}
          canRestore={canRestore}
          canDelete={canDelete}
          uploading={actions.busy === 'upload'}
          downloadingPath={actions.downloadingPath}
          onUpload={(file) => void actions.upload(file)}
          onDownload={(backup) => { if (backup.is_encrypted) setDialog({ kind: 'download', backup }); else void actions.download(backup) }}
          onRestore={(backup) => setDialog({ kind: 'restore', backup })}
          onDelete={(backup) => setDialog({ kind: 'delete', backup })}
          onResend={(backup) => void actions.resendHeld(backup)}
          onDiscard={(backup) => setDialog({ kind: 'discard', backup })}
          fetching={actions.fetching}
        />
        <BackupProfilesSection
          profiles={profiles}
          loading={loading}
          resolveProfileName={resolveProfileName}
          canCreate={canCreate}
          canDelete={canDelete}
          creatingRecommended={actions.busy === 'recommended'}
          onCreate={() => setDialog({ kind: 'edit_profile', profile: null })}
          onCreateRecommended={() => void actions.createRecommended()}
          onEdit={(profile) => setDialog({ kind: 'edit_profile', profile })}
          onRun={(profile) => void actions.run(async () => profile.id)}
          onDelete={(profile) => setDialog({ kind: 'delete_profile', profile })}
        />
        <RetainedConnectionsSection serverId={serverId} canDelete={canDelete} revision={profiles} onDeleted={() => void load(true)} />
      </div>

      {dialog?.kind === 'choose_profile' && <BackupRunProfileModal profiles={profiles} onClose={close} onRun={(id) => { close(); void actions.run(async () => id) }} />}
      {dialog?.kind === 'edit_profile' && <BackupProfileModal serverId={serverId} profile={dialog.profile} serverType={server?.server_type} onSave={(data, forget) => void actions.saveProfile(dialog.profile, data, forget).then(closeIf)} onClose={close} />}
      {dialog?.kind === 'restore' && <RestoreModal serverId={serverId} backup={dialog.backup} onRestore={(request) => actions.restore(request).then(close)} onClose={close} />}
      {dialog?.kind === 'download' && (
        <DecryptDownloadModal backup={dialog.backup} downloading={actions.downloadingPath === dialog.backup.path} onDownload={(backup, options) => actions.download(backup, options).then(closeIf)} onClose={close} />
      )}
      {dialog?.kind === 'delete' && (
        <BackupDeleteModal backup={dialog.backup} deleting={actions.busy === 'delete'} onConfirm={actions.remove} onClose={close} />
      )}
      {dialog?.kind === 'delete_profile' && (
        <ConnectionLossModal
          title={t('backup.delete_profile_title')}
          description={t('backup.delete_profile_desc', { name: resolveProfileName(dialog.profile.name) })}
          details={lossesOf(dialog.profile).map((key) => t(key))}
          count={dialog.profile.external_only_count ?? 0}
          confirmLabel={t('common.delete')}
          busy={actions.busy === 'delete_profile'}
          onClose={close}
          onConfirm={(forget) => void actions.removeProfile(dialog.profile, forget).then(closeIf)}
        />
      )}
      <ConfirmActionModal
        open={dialog?.kind === 'discard'}
        tone="danger"
        loading={actions.busy === 'held'}
        title={t('backup.held_discard_title')}
        description={t('backup.held_discard_desc')}
        confirmLabel={t('backup.held_discard')}
        onCancel={close}
        onConfirm={() => { if (dialog?.kind === 'discard') void actions.discardHeld(dialog.backup).then(closeIf) }}
      />
    </AppLayout>
  )
}
