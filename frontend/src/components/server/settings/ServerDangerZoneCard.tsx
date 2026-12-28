'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server deletion Danger Zone card guarded by server.delete permission and name confirmation.
 * JA: server.delete 権限とサーバー名一致確認を伴う危険ゾーン（削除）カードコンポーネント。
 */

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import SectionCard from '@/components/ui/SectionCard'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { isReauthCancelled } from '@/lib/reauth'
import { deleteServer } from '@/lib/serverDeletion'
import { extractErrorMessage } from '@/lib/utils'
import { MinecraftServer } from '@/types'

interface Props {
  server: MinecraftServer
  canDeleteServer: boolean
}

export default function ServerDangerZoneCard({ server, canDeleteServer }: Props) {
  const { t } = useI18n()
  const router = useRouter()
  const [showDelete, setShowDelete] = useState(false)
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [deleteConfirm, setDeleteConfirm] = useState('')
  const [deleting, setDeleting] = useState(false)

  const handleDelete = async () => {
    if (deleteConfirm !== server.name) {
      toast.error(t('server_settings.danger_confirm_error', { name: server.name }))
      return
    }
    setDeleting(true)
    try {
      const result = await deleteServer(server.id, deleteFiles)
      if (result === 'unconfirmed') toast.error(t('servers.delete_unconfirmed'))
      else if (result === 'removing') toast.success(t('servers.delete_success_removing', { name: server.display_name || server.name }))
      else toast.success(t('server_settings.danger_delete_success'))
      router.push('/servers')
    } catch (err: unknown) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('server_settings.danger_delete_error'), t))
    } finally {
      setDeleting(false)
    }
  }

  const close = () => {
    if (deleting) return
    setShowDelete(false)
    setDeleteConfirm('')
  }

  return (
    <SectionCard title={t('server_settings.danger_title')} icon={Trash2} description={t(canDeleteServer ? 'server_settings.danger_desc' : 'server_settings.permission_delete_required')} className="border-2 border-red-200 dark:border-red-500/40">
      {canDeleteServer && (
        <button type="button" onClick={() => setShowDelete(true)} className="btn-puffy btn-puffy-danger min-h-11 px-5 text-sm">{t('server_settings.danger_delete_btn')}</button>
      )}
      <Dialog
        open={showDelete}
        onClose={close}
        closeOnBackdrop={false}
        size="sm"
        title={t('server_settings.danger_dialog_title', { name: server.display_name || server.name })}
        description={t('server_settings.danger_warning')}
        footer={(
          <>
            <button type="button" onClick={close} disabled={deleting} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
            <button type="button" onClick={() => void handleDelete()} disabled={deleteConfirm !== server.name || deleting} className="btn-puffy btn-puffy-danger min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('server_settings.danger_execute')}</button>
          </>
        )}
      >
        <div className="space-y-5">
          <Switch checked={deleteFiles} onChange={setDeleteFiles} disabled={deleting} label={t('server_settings.danger_delete_files')} description={t(deleteFiles ? 'server_settings.danger_delete_files_on' : 'server_settings.danger_delete_files_off')} />
          <Field label={t('server_settings.danger_confirm_label', { name: server.name })}>
            <input value={deleteConfirm} onChange={(e) => setDeleteConfirm(e.target.value)} placeholder={server.name} autoComplete="off" className={INPUT_CLASS} />
          </Field>
        </div>
      </Dialog>
    </SectionCard>
  )
}
