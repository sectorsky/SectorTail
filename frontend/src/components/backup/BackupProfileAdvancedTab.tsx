'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Advanced configuration tab for BackupProfileModal covering pre/post hooks, retry limit, encryption, and targets.
 * JA: バックアップ事前・事後タスク、再試行回数、暗号化設定、およびリモート保存先を管理する詳細設定タブ。
 */

import { motion } from 'framer-motion'

import BackupStorageTargetsEditor from '@/components/backup/BackupStorageTargetsEditor'
import BackupTaskEditor from '@/components/backup/BackupTaskEditor'
import { useI18n } from '@/contexts/I18nContext'
import type { BackupProfile, BackupStorageTarget, BackupTaskItem } from '@/types'

import { BACKUP_MODAL_INPUT_CLS, BackupNumberField } from './BackupProfileBasicTab'

interface Props {
  serverId: string
  profile?: BackupProfile | null
  preTasks: BackupTaskItem[]
  setPreTasks: (v: BackupTaskItem[]) => void
  postTasks: BackupTaskItem[]
  setPostTasks: (v: BackupTaskItem[]) => void
  retryLimit: number
  setRetryLimit: (v: number) => void
  encryptionPassword: string
  setEncryptionPassword: (v: string) => void
  encryptionPasswordConfirm: string
  setEncryptionPasswordConfirm: (v: string) => void
  isEditingNewPassword: boolean
  passwordMismatch: boolean
  remoteRetentionEnabled: boolean
  setRemoteRetentionEnabled: (v: boolean) => void
  storageTargets: BackupStorageTarget[]
  setStorageTargets: (v: BackupStorageTarget[]) => void
  onPersistDraftBeforeOAuth: () => void
  onOAuthCompleted: () => void
}

export default function BackupProfileAdvancedTab({
  serverId,
  profile,
  preTasks, setPreTasks,
  postTasks, setPostTasks,
  retryLimit, setRetryLimit,
  encryptionPassword, setEncryptionPassword,
  encryptionPasswordConfirm, setEncryptionPasswordConfirm,
  isEditingNewPassword, passwordMismatch,
  remoteRetentionEnabled, setRemoteRetentionEnabled,
  storageTargets, setStorageTargets,
  onPersistDraftBeforeOAuth, onOAuthCompleted,
}: Props) {
  const { t } = useI18n()

  return (
    <motion.div
      key="advanced"
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="space-y-3 sm:space-y-4"
    >
      <div className="grid gap-3 sm:gap-4 lg:grid-cols-2">
        <BackupTaskEditor phase="pre" label={t('backup.pre_tasks')} tasks={preTasks} onChange={setPreTasks} />
        <BackupTaskEditor phase="post" label={t('backup.post_tasks')} tasks={postTasks} onChange={setPostTasks} />
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 sm:gap-3">
        <BackupNumberField
          label={t('backup.retry_limit')}
          tooltip={t('backup.tip_retry_limit')}
          value={retryLimit}
          onCommit={setRetryLimit}
          min={0}
          max={10}
          defaultValue={2}
        />

        <div className="space-y-2">
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
              {t('backup.encryption_pass')}
            </span>
            <input
              type="password"
              value={encryptionPassword}
              onChange={(event) => setEncryptionPassword(event.target.value)}
              className={BACKUP_MODAL_INPUT_CLS}
              placeholder={t('backup.encryption_placeholder')}
            />
            {profile?.has_encryption_password && !isEditingNewPassword && (
              <span className="mt-1 block text-[11px] font-semibold text-gray-500 dark:text-gray-300">
                {t('backup.encryption_saved_hint')}
              </span>
            )}
          </label>
          {isEditingNewPassword && (
            <label className="block">
              <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
                {t('backup.encryption_pass_confirm')}
              </span>
              <input
                type="password"
                value={encryptionPasswordConfirm}
                onChange={(event) => setEncryptionPasswordConfirm(event.target.value)}
                className={`${BACKUP_MODAL_INPUT_CLS} ${passwordMismatch ? 'border-red-400 dark:border-red-500' : ''}`}
                placeholder={t('backup.encryption_pass_confirm_placeholder')}
              />
              {passwordMismatch && (
                <span className="mt-1 block text-[11px] font-bold text-red-600 dark:text-red-400">
                  {t('backup.encryption_pass_mismatch')}
                </span>
              )}
            </label>
          )}
          {(encryptionPassword.trim() !== '' || profile?.has_encryption_password) && (
            <p className="rounded-xl border border-red-300/60 bg-red-50 px-3 py-2 text-[11px] font-semibold leading-snug text-red-700 dark:border-red-700/40 dark:bg-red-900/20 dark:text-red-300">
              {t('backup.encryption_irreversible_warning')}
            </p>
          )}
        </div>
      </div>

      <label className="flex cursor-pointer items-start gap-2.5 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-3 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
        <input
          type="checkbox"
          checked={remoteRetentionEnabled}
          onChange={(event) => setRemoteRetentionEnabled(event.target.checked)}
          className="mt-0.5 rounded"
        />
        <span>
          <span className="block">{t('backup.remote_retention_label')}</span>
          <span className="mt-0.5 block text-[11px] font-normal text-gray-400 dark:text-gray-400">
            {t('backup.remote_retention_hint')}
          </span>
        </span>
      </label>

      <BackupStorageTargetsEditor
        value={storageTargets}
        onChange={setStorageTargets}
        serverId={serverId}
        profileId={profile?.id || null}
        onPersistDraftBeforeOAuth={onPersistDraftBeforeOAuth}
        onOAuthCompleted={onOAuthCompleted}
      />
    </motion.div>
  )
}
