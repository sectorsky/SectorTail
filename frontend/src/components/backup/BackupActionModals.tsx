'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Confirmation and decryption modals for encrypted backup downloads and remote-aware backup deletion.
 * JA: 暗号化バックアップの復号ダウンロード確認および外部ストレージ連動削除確認を提供するモーダル群。
 */
import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { Download, Lock, Trash2, X } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { Backup } from '@/types'

const INPUT_CLASS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

interface DecryptDownloadModalProps {
  backup: Backup | null
  downloading: boolean
  onDownload: (backup: Backup, options: { decrypt: boolean; password?: string }) => Promise<void> | void
  onClose: () => void
}

/**
 * EN: Modal allowing users to download an encrypted archive as-is or decrypted with an optional password override.
 * JA: 暗号化済みアーカイブをそのまま取得するかパスワードで復号して取得するかを選択するモーダル。
 */
export function DecryptDownloadModal({
  backup,
  downloading,
  onDownload,
  onClose,
}: DecryptDownloadModalProps) {
  const { t } = useI18n()
  const [password, setPassword] = useState('')

  useEffect(() => {
    setPassword('')
  }, [backup?.path])

  if (!backup) return null

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => {
        if (!downloading && e.target === e.currentTarget) onClose()
      }}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-md space-y-4 p-6"
      >
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Lock size={18} className="text-purple-500 dark:text-dream-neon-purple" />
            <h3 className="text-lg font-black text-gray-700 dark:text-white">
              {t('backup.download_decrypt_title')}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={downloading}
            className="rounded-xl p-1 text-gray-400 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:hover:bg-dream-border/40"
          >
            <X size={18} />
          </button>
        </div>

        <p className="truncate rounded-2xl bg-pastel-blue/15 px-3 py-2 text-xs font-bold text-gray-700 dark:bg-dream-bg dark:text-gray-200">
          {backup.name}
        </p>

        <label className="block space-y-1.5">
          <span className="block text-xs font-bold text-gray-600 dark:text-gray-300">
            {t('backup.decryption_password_label')}
          </span>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder={t('backup.decryption_password_placeholder')}
            disabled={downloading}
            className={INPUT_CLASS}
          />
          <span className="block text-[11px] text-gray-400 dark:text-gray-400">
            {t('backup.encryption_saved_hint')}
          </span>
        </label>

        <div className="flex flex-col gap-2 pt-2 sm:flex-row">
          <button
            type="button"
            onClick={() => onDownload(backup, { decrypt: false })}
            disabled={downloading}
            className="flex-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-xs font-black text-gray-700 transition hover:bg-pastel-blue/15 disabled:cursor-not-allowed disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
          >
            <Download size={14} className="mr-1.5 inline" />
            {t('backup.download_raw')}
          </button>
          <button
            type="button"
            onClick={() =>
              onDownload(backup, {
                decrypt: true,
                password: password.trim() || undefined,
              })
            }
            disabled={downloading}
            className="btn-puffy flex-1 px-4 py-2.5 text-xs font-black text-gray-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Lock size={14} className="mr-1.5 inline" />
            {downloading ? t('common.loading') : t('backup.download_decrypt')}
          </button>
        </div>
      </motion.div>
    </motion.div>
  )
}

interface BackupDeleteModalProps {
  backup: Backup | null
  deleting: boolean
  onConfirm: (backup: Backup, deleteRemote: boolean) => Promise<void> | void
  onClose: () => void
}

/**
 * EN: Confirmation modal for deleting local backups with an optional toggle to remove remote destination copies.
 * JA: ローカルバックアップの削除と外部ストレージ上のコピー連動削除を選択できる確認モーダル。
 */
export function BackupDeleteModal({
  backup,
  deleting,
  onConfirm,
  onClose,
}: BackupDeleteModalProps) {
  const { t } = useI18n()
  const [deleteRemote, setDeleteRemote] = useState(false)

  useEffect(() => {
    setDeleteRemote(false)
  }, [backup?.path])

  if (!backup) return null

  const hasRemote =
    (backup.sources || []).some((source) => source.kind !== 'local') ||
    (backup.storage_types || []).some((storageType) => storageType !== 'local')

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => {
        if (!deleting && e.target === e.currentTarget) onClose()
      }}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-md space-y-4 p-6"
      >
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Trash2 size={18} className="text-red-500 dark:text-dream-neon-pink" />
            <h3 className="text-lg font-black text-gray-700 dark:text-white">
              {t('backup.delete')}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={deleting}
            className="rounded-xl p-1 text-gray-400 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:hover:bg-dream-border/40"
          >
            <X size={18} />
          </button>
        </div>

        <p className="text-sm font-semibold text-gray-600 dark:text-gray-200">
          {t('backup.delete_confirm')}
        </p>

        <p className="truncate rounded-2xl bg-pastel-blue/15 px-3 py-2 text-xs font-bold text-gray-700 dark:bg-dream-bg dark:text-gray-200">
          {backup.name}
        </p>

        {hasRemote && (
          <label className="flex cursor-pointer items-start gap-2.5 rounded-2xl border border-pastel-pink/40 bg-pastel-pink/10 p-3 text-xs font-bold text-gray-700 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200">
            <input
              type="checkbox"
              checked={deleteRemote}
              onChange={(e) => setDeleteRemote(e.target.checked)}
              disabled={deleting}
              className="mt-0.5 rounded"
            />
            <span>
              <span className="block">{t('backup.delete_remote_label')}</span>
              <span className="mt-0.5 block text-[11px] font-normal text-gray-500 dark:text-gray-400">
                {t('backup.delete_remote_hint')}
              </span>
            </span>
          </label>
        )}

        <div className="flex gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={deleting}
            className="flex-1 rounded-2xl border-2 border-pastel-blue/40 bg-white py-2.5 text-sm font-bold text-gray-600 transition hover:bg-pastel-blue/15 disabled:cursor-not-allowed disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-300"
          >
            {t('common.cancel')}
          </button>
          <button
            type="button"
            onClick={() => onConfirm(backup, deleteRemote)}
            disabled={deleting}
            className="btn-puffy btn-puffy-danger flex-1 py-2.5 text-sm font-black disabled:cursor-not-allowed disabled:opacity-40"
          >
            {deleting ? t('common.deleting') : t('backup.delete')}
          </button>
        </div>
      </motion.div>
    </motion.div>
  )
}
