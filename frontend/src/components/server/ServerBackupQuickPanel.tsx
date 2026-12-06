'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Quick backup management panel on server detail view for listing and manual backup execution.
 * JA: サーバー詳細画面においてバックアップ一覧表示および手動実行を提供するクイックパネル。
 */

import { useMemo, useState } from 'react'
import Link from 'next/link'
import { AnimatePresence, motion } from 'framer-motion'
import { Archive, Lock, Play, RotateCcw } from 'lucide-react'
import toast from 'react-hot-toast'

import BackupRunProfileModal from '@/components/backup/BackupRunProfileModal'
import { backupApi } from '@/lib/api'
import { extractErrorMessage, formatBytes } from '@/lib/utils'
import { useAppSettings } from '@/contexts/SettingsContext'
import { Backup, BackupProfile } from '@/types'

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
  const [profiles, setProfiles] = useState<BackupProfile[]>([])
  const [showModal, setShowModal] = useState(false)
  const hasProfiles = useMemo(() => profiles.length > 0, [profiles])
  // EN: Formats timestamps according to application timezone setting. JA: 全体設定のタイムゾーンに従って日時を書式化。
  const { formatDateTZ } = useAppSettings()

  const openModal = async () => {
    setCreatingBackup(true)
    try {
      const response = await backupApi.listProfiles(serverId)
      setProfiles(response.data)
      setShowModal(true)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('backup.load_error'), t))
    } finally {
      setCreatingBackup(false)
    }
  }

  const runProfile = async (profileId: string) => {
    try {
      await backupApi.runProfile(serverId, profileId)
      window.dispatchEvent(new CustomEvent('task-started'))
      toast.success(t('server_detail.backup_started'))
      setShowModal(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('backup.create_error'), t))
    }
  }

  return (
    <>
      <div className="card-puffy flex h-full flex-col p-5 sm:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 font-black text-gray-800 dark:text-white">
            <Archive size={18} className="text-purple-400" />
            {t('server_detail.backup_panel_title')}
          </h3>
          <div className="flex gap-2">
            {/* EN: Trigger manual backup profile selection modal. JA: 手動バックアップ実行プロファイル選択モーダルを開く。 */}
            <motion.button
              whileHover={{ scale: 1.04, y: -1 }}
              whileTap={{ scale: 0.96 }}
              onClick={openModal}
              disabled={creatingBackup}
              className="btn-puffy px-4 py-2 text-xs font-black text-gray-700 disabled:opacity-70"
            >
              <Play size={13} className="mr-1.5 inline" />
              {creatingBackup ? t('backup.creating') : t('server_detail.backup_create_btn')}
            </motion.button>
            <Link href={`/servers/${serverId}/backup`}>
              <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} className="rounded-2xl border-2 border-pastel-blue/40 px-3 py-2 text-xs font-bold text-gray-500 transition-colors hover:bg-pastel-blue/10 dark:border-dream-border dark:text-gray-200 dark:hover:bg-dream-surface">
                {t('server_detail.backup_all_link')}
              </motion.button>
            </Link>
          </div>
        </div>

        {loadingBackups ? (
          <div className="py-6 text-center text-sm text-gray-400">{t('server_detail.backup_loading')}</div>
        ) : backups.length === 0 ? (
          <div className="py-8 text-center text-gray-400">
            <Archive size={32} className="mx-auto mb-2 opacity-30" />
            <p className="text-sm font-semibold">{t('server_detail.backup_empty')}</p>
          </div>
        ) : (
          <div className="space-y-2">
            {backups.slice(0, 3).map((backup) => (
              <div key={backup.path} className="flex items-center justify-between rounded-2xl bg-pastel-blue/10 px-4 py-3 dark:bg-dream-surface">
                <div className="flex min-w-0 items-center gap-3">
                  <Archive size={16} className="shrink-0 text-blue-400" />
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <p className="truncate text-sm font-bold text-gray-700 dark:text-white">{backup.name}</p>
                      {backup.is_encrypted && (
                        <span className="inline-flex shrink-0 items-center gap-0.5 rounded-full bg-pastel-purple/30 px-1.5 py-0.5 text-[10px] font-black text-purple-700 dark:bg-dream-neon-purple/20 dark:text-dream-neon-purple">
                          <Lock size={10} />
                          {t('backup.encrypted_badge')}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-gray-400">{formatDateTZ(backup.created_at)} · {formatBytes(backup.size_bytes)}</p>
                  </div>
                </div>
                <motion.button whileHover={{ scale: 1.08 }} whileTap={{ scale: 0.95 }} onClick={() => onRestore(backup)} className="ml-2 flex shrink-0 items-center gap-1 rounded-xl bg-blue-50 px-3 py-1.5 text-xs font-bold text-blue-500 transition-colors hover:bg-blue-100 dark:bg-blue-900/30 dark:text-blue-300">
                  <RotateCcw size={12} /> {t('server_detail.restore_btn')}
                </motion.button>
              </div>
            ))}
            {backups.length > 3 && (
              <p className="pt-1 text-center text-xs text-gray-400">
                {t('server_detail.more_backups', { count: backups.length - 3 })} ―
                <Link href={`/servers/${serverId}/backup`} className="ml-1 text-blue-400 underline">{t('server_detail.all_backups_link')}</Link>
              </p>
            )}
          </div>
        )}
      </div>

      <AnimatePresence>
        {showModal && <BackupRunProfileModal profiles={profiles} onClose={() => setShowModal(false)} onRun={runProfile} />}
      </AnimatePresence>

      {showModal && !hasProfiles && (
        <div className="sr-only">{t('backup.no_profiles')}</div>
      )}
    </>
  )
}
