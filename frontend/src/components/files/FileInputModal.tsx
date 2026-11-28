'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Unified input modal replacing browser prompts for file/folder creation, archive compression, extraction target, and chmod.
 * JA: ファイル/フォルダ新規作成、アーカイブ圧縮・展開先指定、および権限変更を行う統一入力モーダル。
 */

import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { X } from 'lucide-react'

export type FileInputModalConfig =
  | { mode: 'new_file'; currentPath: string }
  | { mode: 'new_folder'; currentPath: string }
  | { mode: 'compress'; paths: string[]; currentPath: string }
  | { mode: 'extract'; path: string }
  | { mode: 'chmod'; path: string }

interface FileInputModalProps {
  config: FileInputModalConfig | null
  busy: boolean
  t: (key: string, params?: Record<string, string | number>) => string
  onClose: () => void
  onSubmit: (value: string, extra?: { format?: 'zip' | 'tar.gz' }) => Promise<void> | void
}

const CHMOD_PRESETS = ['0644', '0755', '0600'] as const

export default function FileInputModal({ config, busy, t, onClose, onSubmit }: FileInputModalProps) {
  const [value, setValue] = useState('')
  const [archiveFormat, setArchiveFormat] = useState<'zip' | 'tar.gz'>('zip')

  useEffect(() => {
    if (!config) return
    if (config.mode === 'compress') {
      setArchiveFormat('zip')
      setValue('archive.zip')
    } else if (config.mode === 'chmod') {
      setValue('0644')
    } else {
      setValue('')
    }
  }, [config])

  if (!config) return null

  const titleKey: Record<FileInputModalConfig['mode'], string> = {
    new_file: 'files.new_file',
    new_folder: 'files.new_folder',
    compress: 'files.archive_modal_title',
    extract: 'files.extract_dest_title',
    chmod: 'files.chmod_title',
  }

  const placeholderKey: Record<FileInputModalConfig['mode'], string> = {
    new_file: 'files.file_name_placeholder',
    new_folder: 'files.folder_placeholder',
    compress: 'files.archive_name_prompt',
    extract: 'files.extract_dest_placeholder',
    chmod: 'files.chmod_placeholder',
  }

  const handleFormatSwitch = (nextFmt: 'zip' | 'tar.gz') => {
    setArchiveFormat(nextFmt)
    setValue((prev) => {
      const stripped = prev.replace(/\.(zip|tar\.gz|tgz)$/i, '') || 'archive'
      return `${stripped}.${nextFmt === 'tar.gz' ? 'tar.gz' : 'zip'}`
    })
  }

  const canSubmit = config.mode === 'extract' ? true : Boolean(value.trim())

  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!canSubmit || busy) return
    await onSubmit(value.trim(), config.mode === 'compress' ? { format: archiveFormat } : undefined)
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm"
      onClick={(e) => {
        if (e.target === e.currentTarget && !busy) onClose()
      }}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20, opacity: 0 }}
        animate={{ scale: 1, y: 0, opacity: 1 }}
        exit={{ scale: 0.9, y: 20, opacity: 0 }}
        transition={{ type: 'spring', damping: 26, stiffness: 310 }}
        className="card-puffy w-full max-w-md space-y-4 p-5"
      >
        <div className="flex items-center justify-between">
          <h3 className="text-base font-black text-gray-800 dark:text-white">{t(titleKey[config.mode])}</h3>
          <button
            type="button"
            disabled={busy}
            onClick={onClose}
            aria-label={t('common.close')}
            className="rounded-xl p-1 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg"
          >
            <X size={16} />
          </button>
        </div>

        <form onSubmit={handleFormSubmit} className="space-y-3">
          {config.mode === 'compress' && (
            <div className="flex gap-2">
              {(['zip', 'tar.gz'] as const).map((fmt) => (
                <button
                  key={fmt}
                  type="button"
                  onClick={() => handleFormatSwitch(fmt)}
                  className={`flex-1 rounded-xl border-2 py-1.5 text-xs font-black uppercase transition-colors ${
                    archiveFormat === fmt
                      ? 'border-pastel-blue bg-pastel-blue/30 text-gray-800 dark:border-dream-neon-blue dark:bg-dream-neon-blue/25 dark:text-white'
                      : 'border-pastel-blue/25 bg-white text-gray-500 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                  }`}
                >
                  .{fmt}
                </button>
              ))}
            </div>
          )}

          {config.mode === 'chmod' && (
            <div className="space-y-1.5">
              <p className="font-mono text-xs text-gray-500 dark:text-gray-400">{config.path}</p>
              <div className="flex gap-1.5">
                {CHMOD_PRESETS.map((preset) => (
                  <button
                    key={preset}
                    type="button"
                    onClick={() => setValue(preset)}
                    className={`rounded-xl border px-3 py-1 font-mono text-xs font-bold ${
                      value === preset
                        ? 'border-pastel-blue bg-pastel-blue/30 text-gray-800 dark:border-dream-neon-blue dark:text-white'
                        : 'border-pastel-blue/30 bg-white text-gray-500 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
                    }`}
                  >
                    {preset}
                  </button>
                ))}
              </div>
            </div>
          )}

          <input
            autoFocus
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder={t(placeholderKey[config.mode])}
            className="w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              disabled={busy}
              onClick={onClose}
              className="rounded-xl border border-pastel-blue/30 bg-white px-4 py-2 text-xs font-bold text-gray-600 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={!canSubmit || busy}
              className="btn-puffy px-5 py-2 text-xs font-bold text-gray-800 disabled:opacity-45"
            >
              {t('common.confirm')}
            </button>
          </div>
        </form>
      </motion.div>
    </div>
  )
}
