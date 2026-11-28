'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server import modal wizard container with isolated Upload and Local Registration tabs.
 * JA: 独立した状態を持つアップロードタブとローカル登録タブを切り替えるサーバーインポートウィザード。
 */
import { useState } from 'react'
import { motion } from 'framer-motion'
import { FolderOpen, Upload, X } from 'lucide-react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import ImportLocalTab from './ImportLocalTab'
import ImportUploadTab from './ImportUploadTab'
import { useImportUpload } from './useImportUpload'

interface Props {
  onClose: () => void
  onImported: () => void
}

export default function ImportModal({ onClose, onImported }: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<'upload' | 'local'>('upload')
  const uploadState = useImportUpload({ onClose, onImported, t })

  const handleClose = () => {
    if (['created', 'uploading'].includes(uploadState.status)) {
      toast.success(t('import.bg_continue_toast'))
    }
    onClose()
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] overflow-y-auto"
      >
        <button
          onClick={handleClose}
          className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"
          aria-label={t('common.close')}
        >
          <X size={18} />
        </button>
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-2">{t('import.title')}</h2>
        <p className="text-sm text-gray-400 mb-5">{t('import.desc')}</p>

        <div className="flex gap-2 mb-5 p-1 bg-pastel-blue/10 rounded-2xl">
          {(['upload', 'local'] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setTab(m)}
              className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-xl font-bold text-sm transition-all ${
                tab === m
                  ? 'bg-white dark:bg-dream-surface shadow-btn text-gray-700 dark:text-white'
                  : 'text-gray-400 hover:text-gray-600'
              }`}
            >
              {m === 'upload' ? (
                <>
                  <Upload size={14} /> {t('import.tab_upload')}
                </>
              ) : (
                <>
                  <FolderOpen size={14} /> {t('import.tab_local')}
                </>
              )}
            </button>
          ))}
        </div>

        <div className={tab === 'upload' ? 'block' : 'hidden'}>
          <ImportUploadTab state={uploadState} />
        </div>
        <div className={tab === 'local' ? 'block' : 'hidden'}>
          <ImportLocalTab onClose={onClose} onImported={onImported} />
        </div>
      </motion.div>
    </motion.div>
  )
}
