'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shown while a restore that was cut short keeps the server from starting: restore again, or start it regardless.
 * JA: 途中で止まった復元のためにサーバーを起動できない間に示す案内。もう一度復元するか、そのまま起動できるようにする。
 */
import { useEffect, useState } from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { extractErrorMessage } from '@/lib/utils'
import type { Backup } from '@/types'

interface Props {
  serverId: string
  backups: Backup[]
  canRestore: boolean
  onRestore: (backup: Backup) => void
}

export default function InterruptedRestoreNotice({ serverId, backups, canRestore, onRestore }: Props) {
  const { t } = useI18n()
  const [marker, setMarker] = useState<{ name: string; backup_id: string } | null>(null)
  const [asking, setAsking] = useState(false)

  useEffect(() => {
    let active = true
    backupApi.serverStatus(serverId)
      .then(({ data }) => { if (active) setMarker(data?.incomplete_restore ?? null) })
      .catch((error) => logger.warn('[backup] restore state unavailable', error))
    return () => { active = false }
  }, [serverId, backups])

  const clear = async () => {
    try {
      await backupApi.clearInterruptedRestore(serverId)
      setMarker(null)
    } catch (error) {
      toast.error(extractErrorMessage(error, t('common.error'), t))
    } finally {
      setAsking(false)
    }
  }

  if (!marker) return null
  const backup = backups.find((item) => item.id === marker.backup_id)
  return (
    <section role="alert" className="flex flex-wrap items-center gap-4 rounded-3xl bg-red-50 p-5 dark:bg-red-500/10">
      <AlertTriangle size={24} aria-hidden="true" className="shrink-0 text-red-600 dark:text-red-300" />
      <div className="min-w-0 flex-1 basis-64">
        <h2 className="text-base font-extrabold text-red-700 dark:text-red-200">{t('backup.interrupted_title')}</h2>
        <p className="break-words text-sm font-medium text-red-700 dark:text-red-200">{t('backup.interrupted_desc', { name: marker.name })}</p>
      </div>
      {canRestore && (
        <div className="flex flex-wrap gap-2.5">
          {backup && (
            <button type="button" onClick={() => onRestore(backup)} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-4 text-sm">
              <RotateCcw size={16} aria-hidden="true" /> {t('backup.restore')}
            </button>
          )}
          <button type="button" onClick={() => setAsking(true)} className="btn-plain min-h-11 px-4 text-sm">{t('backup.interrupted_clear')}</button>
        </div>
      )}
      <ConfirmActionModal
        open={asking}
        tone="danger"
        title={t('backup.interrupted_clear_title')}
        description={t('backup.interrupted_clear_desc')}
        confirmLabel={t('backup.interrupted_clear')}
        onCancel={() => setAsking(false)}
        onConfirm={() => void clear()}
      />
    </section>
  )
}
