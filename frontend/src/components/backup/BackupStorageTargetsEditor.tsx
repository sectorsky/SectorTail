'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: List of the places backups are saved to besides this device, such as cloud storage or a NAS.
 * JA: バックアップを保存する、ローカル以外の場所の一覧。クラウドや NAS などを登録する。
 */
import { useState } from 'react'
import { Plus } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import ConnectionLossModal from '@/components/backup/ConnectionLossModal'
import DestinationBrowserModal from '@/components/backup/destination/DestinationBrowserModal'
import { useStorageTypeLabel } from '@/components/backup/destination/DestinationForms'
import StorageTargetCard from '@/components/backup/destination/StorageTargetCard'
import { useI18n } from '@/contexts/I18nContext'
import { canRefreshOAuth, useStorageOAuth } from '@/hooks/useStorageOAuth'
import { useStorageTargets } from '@/hooks/useStorageTargets'
import { canBrowseDestination, isOAuthType, readCredentials } from '@/lib/authState'
import type { BackupStorageTarget } from '@/types'

interface Props {
  value: BackupStorageTarget[]
  onChange: (targets: BackupStorageTarget[]) => void
  serverId: string
  /** EN: Empty until the settings are saved for the first time. JA: 設定を初めて保存するまでは空。 */
  profileId: string | null
  /** EN: Place that supplies the others, if any. JA: ほかの場所への中継元になる場所。ない場合もある。 */
  relaySourceId: string | null
  /** EN: Number of backups that exist only at a place, by its ID. JA: その場所にしかないバックアップの件数（場所の ID ごと）。 */
  externalOnly: Record<string, number>
  onPersistDraft: () => void
  onForgetConnection: (id: string) => void
}

export default function BackupStorageTargetsEditor({ value, onChange, serverId, profileId, relaySourceId, externalOnly, onPersistDraft, onForgetConnection }: Props) {
  const { t } = useI18n()
  const typeLabel = useStorageTypeLabel()
  const editor = useStorageTargets({ value, onChange, serverId, profileId })
  const oauth = useStorageOAuth({ profileId, vaultClients: editor.vaultClients, patch: editor.patch, onPersistDraft })
  const [browsing, setBrowsing] = useState<BackupStorageTarget | null>(null)
  const [removing, setRemoving] = useState<BackupStorageTarget | null>(null)

  const openFolders = (target: BackupStorageTarget) => {
    if (canBrowseDestination(target.storage_type, readCredentials(target), target)) setBrowsing(target)
    else toast.error(t(isOAuthType(target.storage_type) ? 'backup.destination.authOauthFirst' : 'backup.destination.authInputsFirst'))
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="min-w-0 flex-1 basis-64 text-sm text-gray-600 dark:text-gray-300">{t(relaySourceId ? 'backup.relay_hint' : 'backup.storage_targets_hint')}</p>
        <button type="button" onClick={editor.add} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
          <Plus size={17} aria-hidden="true" /> {t('backup.add_storage_target')}
        </button>
      </div>

      {editor.targets.length === 0 && (
        <p className="rounded-3xl surface-inset px-4 py-8 text-center text-sm font-medium text-gray-600 dark:text-gray-300">{t('backup.storage_targets_empty')}</p>
      )}
      {editor.targets.map((target, index) => (
        <StorageTargetCard
          key={target.id}
          target={target}
          isFirst={index === 0}
          isLast={index === editor.targets.length - 1}
          isRelaySource={target.id === relaySourceId}
          vaultClient={editor.vaultClients.find((client) => client.provider === target.storage_type) ?? null}
          testing={editor.testingId === target.id}
          uploading={editor.uploadingId === target.id}
          signingIn={oauth.busyId === target.id}
          canRefresh={canRefreshOAuth(target, profileId)}
          canUploadSample={Boolean(profileId) && target.auth_state === 'authenticated'}
          onPatch={(patch, credentials) => editor.patch(target.id, patch, credentials)}
          onPath={(path) => editor.setPath(target, path)}
          onMove={(delta) => editor.move(target.id, delta)}
          onRemove={() => { if (externalOnly[target.id]) setRemoving(target); else editor.remove(target.id) }}
          onBrowse={() => openFolders(target)}
          onTest={() => void editor.test(target)}
          onUploadSample={(file) => void editor.uploadSample(target, file)}
          onSignIn={() => void oauth.signIn(target)}
          onRefresh={() => void oauth.refresh(target)}
        />
      ))}

      {browsing && (
        <DestinationBrowserModal
          onClose={() => setBrowsing(null)}
          title={`${typeLabel(browsing.storage_type)} — ${t('backup.destination.browserTitle')}`}
          serverId={serverId}
          profileId={profileId}
          target={browsing}
          onConfirm={(path, displayPath) => editor.chooseFolder(browsing, path, displayPath)}
        />
      )}
      {removing && (
        <ConnectionLossModal
          title={t('backup.remove_target_title')}
          description={t('backup.remove_target_desc', { name: removing.name })}
          confirmLabel={t('backup.destination.removeTitle')}
          count={externalOnly[removing.id]}
          onClose={() => setRemoving(null)}
          onConfirm={(forget) => {
            if (forget) onForgetConnection(removing.id)
            editor.remove(removing.id)
            setRemoving(null)
          }}
        />
      )}
      <ConfirmActionModal
        open={oauth.askingCode}
        title={t('backup.destination.oauthBtn')}
        description={t('backup.destination.oauthManualPrompt')}
        confirmLabel={t('common.confirm')}
        tone="info"
        zIndexClass="z-[60]"
        inputConfig={{ label: t('backup.destination.oauthManualPrompt'), placeholder: t('backup.destination.oauthManualPlaceholder'), required: true, maxLength: 2048 }}
        onConfirm={(code) => oauth.answerCode((code || '').trim() || null)}
        onCancel={() => oauth.answerCode(null)}
      />
    </div>
  )
}
