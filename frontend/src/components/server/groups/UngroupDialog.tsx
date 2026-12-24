'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirms breaking up a server group. The servers themselves stay as they are.
 * JA: サーバーグループを解除する確認。サーバー本体はそのまま残る。
 */
import { useState } from 'react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useI18n } from '@/contexts/I18nContext'
import { serverGroupApi, type ServerGroup } from '@/lib/api/serverGroups'
import { extractErrorMessage } from '@/lib/utils'

interface UngroupDialogProps {
  group: ServerGroup
  onClose: () => void
  onDone: () => void
}

export default function UngroupDialog({ group, onClose, onDone }: UngroupDialogProps) {
  const { t } = useI18n()
  const [busy, setBusy] = useState(false)

  const run = async () => {
    setBusy(true)
    try {
      await serverGroupApi.remove(group.id)
      toast.success(t('server_groups.ungrouped'))
      onDone()
      onClose()
    } catch (err) {
      toast.error(extractErrorMessage(err, t('common.error'), t))
      setBusy(false)
    }
  }

  return (
    <ConfirmActionModal
      open
      tone="warning"
      title={t('server_groups.ungroup')}
      description={t('server_groups.ungroup_confirm', { name: group.name })}
      confirmLabel={t('server_groups.ungroup')}
      loading={busy}
      onCancel={onClose}
      onConfirm={() => void run()}
    />
  )
}
