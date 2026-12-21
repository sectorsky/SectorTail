'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog shell orchestrating backup profile basic, target selection, and advanced tabs.
 * JA: バックアッププロファイルの基本設定・対象選択・詳細設定タブを統括するモーダルシェル。
 */

import { useMemo, useRef } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { HardDrive, Save, Settings, Shield, X } from 'lucide-react'

import BackupPathTree from '@/components/backup/BackupPathTree'
import BackupProfileAdvancedTab from '@/components/backup/BackupProfileAdvancedTab'
import BackupProfileBasicTab from '@/components/backup/BackupProfileBasicTab'
import { useI18n } from '@/contexts/I18nContext'
import { useBackupProfileForm } from '@/hooks/useBackupProfileForm'
import type { BackupProfile } from '@/types'

interface Props {
  serverId: string
  profile?: BackupProfile | null
  onSave: (data: any) => void
  onClose: () => void
}

export default function BackupProfileModal({ serverId, profile, onSave, onClose }: Props) {
  const { t } = useI18n()
  const form = useBackupProfileForm({ serverId, profile, onSave })

  const tabs = useMemo(
    () => [
      { id: 'basic' as const, label: t('backup.tab_basic'), icon: Settings },
      { id: 'target' as const, label: t('backup.tab_target'), icon: HardDrive },
      { id: 'advanced' as const, label: t('backup.tab_advanced'), icon: Shield },
    ],
    [t],
  )

  const backdropMouseDownTargetRef = useRef<EventTarget | null>(null)
  const handleBackdropMouseDown = (event: React.MouseEvent) => {
    backdropMouseDownTargetRef.current = event.target
  }
  const handleBackdropMouseUp = (event: React.MouseEvent) => {
    const downTarget = backdropMouseDownTargetRef.current
    backdropMouseDownTargetRef.current = null
    if (!downTarget) return
    if (event.target !== event.currentTarget || downTarget !== event.currentTarget) return
    if (Date.now() < form.oauthGuardUntilRef.current) return
    onClose()
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-2 backdrop-blur-sm sm:p-4"
      onMouseDown={handleBackdropMouseDown}
      onMouseUp={handleBackdropMouseUp}
    >
      <motion.div
        initial={{ scale: 0.92, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.92, y: 20 }}
        className="card-puffy relative flex max-h-[94vh] w-full max-w-5xl flex-col p-4 sm:p-6"
        onMouseDown={(ev) => ev.stopPropagation()}
        onMouseUp={(ev) => ev.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute right-3 top-3 rounded-2xl p-2 text-gray-400 transition hover:bg-white/60 sm:right-4 sm:top-4 dark:hover:bg-dream-surface"
        >
          <X size={18} />
        </button>

        <h2 className="mb-3 text-lg font-black text-gray-800 sm:mb-4 sm:text-xl dark:text-white">
          {profile ? t('backup.edit_profile') : t('backup.create_profile')}
        </h2>

        <div className="mb-3 flex flex-wrap gap-2 sm:mb-4">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => form.setTab(id)}
              className={`rounded-2xl px-3 py-2 text-xs font-black transition sm:px-4 sm:text-sm ${
                form.tab === id
                  ? 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:text-white'
                  : 'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'
              }`}
            >
              <Icon size={14} className="mr-1 inline sm:mr-2" />
              {label}
            </button>
          ))}
        </div>

        <form onSubmit={form.submit} className="flex-1 space-y-3 overflow-y-auto pr-1 sm:space-y-4">
          <AnimatePresence mode="wait">
            {form.tab === 'basic' && (
              <BackupProfileBasicTab
                name={form.name}
                setName={form.setName}
                maxKeepCount={form.maxKeepCount}
                setMaxKeepCount={form.setMaxKeepCount}
                maxKeepBytes={form.maxKeepBytes}
                setMaxKeepBytes={form.setMaxKeepBytes}
                maxKeepDays={form.maxKeepDays}
                setMaxKeepDays={form.setMaxKeepDays}
                format={form.format}
                setFormat={form.setFormat}
                storagePath={form.storagePath}
                setStoragePath={form.setStoragePath}
                compressionMode={form.compressionMode}
                setCompressionMode={form.setCompressionMode}
                compressionPreset={form.compressionPreset}
                setCompressionPreset={form.setCompressionPreset}
                compressionLevel={form.compressionLevel}
                setCompressionLevel={form.setCompressionLevel}
              />
            )}

            {form.tab === 'target' && (
              <motion.div
                key="target"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                className="space-y-3 sm:space-y-4"
              >
                <div className="flex flex-wrap items-center gap-2 rounded-[28px] border border-pastel-blue/30 bg-white/60 px-3 py-3 sm:gap-3 sm:px-4 dark:border-dream-border dark:bg-dream-surface/70">
                  <span className="text-xs font-black text-gray-500 dark:text-gray-300">
                    {t('backup.target_mode_label')}:
                  </span>
                  {(['include', 'exclude'] as const).map((m) => (
                    <label key={m} className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-200">
                      <input
                        type="radio"
                        name="target-mode"
                        value={m}
                        checked={form.targetMode === m}
                        onChange={() => form.setTargetMode(m)}
                        className="h-4 w-4 accent-pink-500"
                      />
                      {t(`backup.target_mode_${m}`)}
                    </label>
                  ))}
                  <span className="w-full text-[11px] text-gray-400 sm:ml-auto sm:w-auto">
                    {t('backup.target_mode_hint')}
                  </span>
                </div>
                <BackupPathTree
                  key="path-tree"
                  serverId={serverId}
                  mode={form.targetMode}
                  selected={form.currentSelected}
                  onChange={form.onCurrentChange}
                />
              </motion.div>
            )}

            {form.tab === 'advanced' && (
              <BackupProfileAdvancedTab
                serverId={serverId}
                profile={profile}
                preTasks={form.preTasks}
                setPreTasks={form.setPreTasks}
                postTasks={form.postTasks}
                setPostTasks={form.setPostTasks}
                retryLimit={form.retryLimit}
                setRetryLimit={form.setRetryLimit}
                encryptionPassword={form.encryptionPassword}
                setEncryptionPassword={form.setEncryptionPassword}
                encryptionPasswordConfirm={form.encryptionPasswordConfirm}
                setEncryptionPasswordConfirm={form.setEncryptionPasswordConfirm}
                isEditingNewPassword={form.isEditingNewPassword}
                passwordMismatch={form.passwordMismatch}
                remoteRetentionEnabled={form.remoteRetentionEnabled}
                setRemoteRetentionEnabled={form.setRemoteRetentionEnabled}
                storageTargets={form.storageTargets}
                setStorageTargets={form.setStorageTargets}
                onPersistDraftBeforeOAuth={form.persistDraft}
                onOAuthCompleted={form.handleOAuthCompleted}
              />
            )}
          </AnimatePresence>

          <div className="flex gap-2 pt-2 sm:gap-3">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 rounded-2xl border-2 border-gray-200 py-3 text-sm font-bold text-gray-500 transition hover:bg-gray-50 dark:border-dream-border dark:text-gray-300 dark:hover:bg-dream-surface"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={form.passwordMismatch}
              className="btn-puffy flex-1 py-3 text-sm font-bold text-gray-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Save size={16} className="mr-2 inline" />
              {t('common.save')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
