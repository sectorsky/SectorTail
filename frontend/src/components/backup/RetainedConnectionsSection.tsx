'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Connections that outlived their settings because some backups exist only there. Shown so that nobody is surprised
 *     by credentials that are still stored, and each one can be deleted at once.
 * JA: そこにしかないバックアップのために、設定より長く残している接続情報。気付かないうちに認証情報が残ることがないよう
 *     一覧で示し、その場で消せるようにする。
 */
import { useCallback, useEffect, useState } from 'react'
import { KeyRound } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useStorageTypeLabel } from '@/components/backup/destination/DestinationForms'
import SectionCard from '@/components/ui/SectionCard'
import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { extractErrorMessage } from '@/lib/utils'
import type { BackupStorageType, RetainedBackupConnection } from '@/types'

interface Props {
  serverId: string
  canDelete: boolean
  /** EN: Changes whenever backups or settings were reloaded. JA: バックアップや設定を読み込み直すたびに変わる値。 */
  revision: unknown
  onDeleted: () => void
}

export default function RetainedConnectionsSection({ serverId, canDelete, revision, onDeleted }: Props) {
  const { t } = useI18n()
  const typeLabel = useStorageTypeLabel()
  const [connections, setConnections] = useState<RetainedBackupConnection[]>([])
  const [asking, setAsking] = useState<RetainedBackupConnection | null>(null)
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => backupApi.connections(serverId)
    .then(({ data }) => setConnections(data?.connections ?? []))
    .catch((error) => logger.warn('[backup] retained connections unavailable', error)), [serverId])

  useEffect(() => { void load() }, [load, revision])

  const remove = async (connection: RetainedBackupConnection) => {
    setBusy(true)
    try {
      await backupApi.deleteConnection(serverId, connection.id)
      toast.success(t('backup.connection_deleted'))
      setAsking(null)
      await load()
      onDeleted()
    } catch (error) {
      toast.error(extractErrorMessage(error, t('common.error'), t))
    } finally {
      setBusy(false)
    }
  }

  if (connections.length === 0) return null
  return (
    <SectionCard title={t('backup.connections_title')} icon={KeyRound} description={t('backup.connections_desc')}>
      <ul className="space-y-2.5">
        {connections.map((connection) => (
          <li key={connection.id} className="flex flex-wrap items-center gap-3 rounded-3xl surface-inset p-4">
            <div className="min-w-0 flex-1 basis-48">
              <p className="break-words text-base font-extrabold text-gray-800 dark:text-white">{connection.name || typeLabel(connection.storage_type as BackupStorageType)}</p>
              <p className="text-sm text-gray-600 dark:text-gray-300">
                {[typeLabel(connection.storage_type as BackupStorageType), t('backup.connection_count', { count: connection.backup_count })].join(t('ui.list_separator'))}
              </p>
            </div>
            {canDelete && <button type="button" onClick={() => setAsking(connection)} className="btn-plain min-h-11 px-4 text-sm">{t('backup.connection_delete')}</button>}
          </li>
        ))}
      </ul>
      <ConfirmActionModal
        open={asking !== null}
        tone="danger"
        loading={busy}
        title={t('backup.connection_delete_title')}
        description={t('backup.connection_delete_desc', { name: asking?.name ?? '', count: asking?.backup_count ?? 0 })}
        confirmLabel={t('backup.connection_delete')}
        onCancel={() => setAsking(null)}
        onConfirm={() => { if (asking) void remove(asking) }}
      />
    </SectionCard>
  )
}
