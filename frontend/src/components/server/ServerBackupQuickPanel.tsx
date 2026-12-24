'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Recent backups on the server overview: save now, or go back to one of the last few. Saving works without any
 *     setup, because the basic settings are created on first use.
 * JA: 概要画面に置く最近のバックアップ。今すぐ保存する操作と、直近の保存に戻す操作を提供する。初めて使うときに
 *     基本の設定を作るため、準備をしていなくても保存できる。
 */
import { useState } from 'react'
import Link from 'next/link'
import { AnimatePresence } from 'framer-motion'
import { Archive, Lock, RotateCcw, Save } from 'lucide-react'
import toast from 'react-hot-toast'
import BackupRunProfileModal from '@/components/backup/BackupRunProfileModal'
import SectionCard from '@/components/ui/SectionCard'
import { useAuth } from '@/contexts/AuthContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { backupApi } from '@/lib/api'
import { AUTO_BACKUP_GENERATIONS } from '@/lib/autoBackup'
import { PERM } from '@/lib/permissions'
import { extractErrorMessage, formatBytes } from '@/lib/utils'
import type { Backup, BackupProfile } from '@/types'

interface Props {
  backups: Backup[]
  creatingBackup: boolean
  loadingBackups: boolean
  serverId: string
  setCreatingBackup: (value: boolean) => void
  t: (key: string, params?: Record<string, string | number>) => string
  onRestore: (backup: Backup) => Promise<void> | void
}

export default function ServerBackupQuickPanel({ backups, creatingBackup, loadingBackups, serverId, setCreatingBackup, t, onRestore }: Props) {
  const { hasServerPermission } = useAuth()
  const { formatDateTZ } = useAppSettings()
  const [choices, setChoices] = useState<BackupProfile[] | null>(null)
  const canCreate = hasServerPermission(PERM.BACKUP_CREATE, serverId)
  const canRestore = hasServerPermission(PERM.BACKUP_RESTORE, serverId)

  const run = async (profileId: string, message: string) => {
    await backupApi.runProfile(serverId, profileId)
    window.dispatchEvent(new CustomEvent('task-started'))
    toast.success(message)
    setChoices(null)
  }

  const saveNow = async () => {
    setCreatingBackup(true)
    try {
      const profiles = (await backupApi.listProfiles(serverId)).data as BackupProfile[]
      if (profiles.length > 1) {
        setChoices(profiles)
      } else if (profiles.length === 1) {
        await run(profiles[0].id, t('server_detail.backup_started'))
      } else {
        const { data } = await backupApi.createProfile(serverId, { name: t('care.backup_profile_name'), max_keep_count: AUTO_BACKUP_GENERATIONS })
        await run(data.id, t('backup.quick_first'))
      }
    } catch (err) {
      toast.error(extractErrorMessage(err, t('backup.create_error'), t))
    } finally {
      setCreatingBackup(false)
    }
  }

  return (
    <SectionCard
      title={t('server_detail.backup_panel_title')}
      icon={Archive}
      actions={
        <>
          {canCreate && (
            <button type="button" onClick={() => void saveNow()} disabled={creatingBackup} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-4 text-sm disabled:opacity-60">
              <Save size={16} aria-hidden="true" /> {creatingBackup ? t('backup.creating') : t('server_detail.backup_create_btn')}
            </button>
          )}
          <Link href={`/servers/${serverId}/backup`} className="btn-plain inline-flex min-h-11 items-center px-4 text-sm">{t('server_detail.backup_all_link')}</Link>
        </>
      }
    >
      {loadingBackups ? (
        <p className="text-sm font-semibold text-gray-600 dark:text-gray-300">{t('server_detail.backup_loading')}</p>
      ) : backups.length === 0 ? (
        <p className="text-sm font-semibold text-gray-600 dark:text-gray-300">{t('server_detail.backup_empty')}</p>
      ) : (
        <ul className="space-y-2.5">
          {backups.slice(0, 3).map((backup) => (
            <li key={backup.path} className="flex items-center gap-3 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
              <div className="min-w-0 flex-1">
                <p className="text-base font-extrabold text-gray-800 dark:text-white">{formatDateTZ(backup.created_at)}</p>
                <p className="flex flex-wrap items-center gap-x-2 break-all text-sm text-gray-600 dark:text-gray-300">
                  {backup.name}{t('ui.list_separator')}{formatBytes(backup.size_bytes)}
                  {backup.is_encrypted && <span className="inline-flex items-center gap-1 font-bold text-purple-700 dark:text-dream-neon-purple"><Lock size={13} aria-hidden="true" /> {t('backup.encrypted_badge')}</span>}
                </p>
              </div>
              {canRestore && (
                <button type="button" onClick={() => void onRestore(backup)} className="btn-plain inline-flex min-h-11 shrink-0 items-center gap-2 px-3.5 text-sm">
                  <RotateCcw size={16} aria-hidden="true" /> {t('server_detail.restore_btn')}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      <AnimatePresence>
        {choices && <BackupRunProfileModal profiles={choices} onClose={() => setChoices(null)} onRun={(id) => void run(id, t('server_detail.backup_started')).catch((err) => toast.error(extractErrorMessage(err, t('backup.create_error'), t)))} />}
      </AnimatePresence>
    </SectionCard>
  )
}
