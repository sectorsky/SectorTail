'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal dialog prompting for a new filename or directory name.
 * JA: 新しいファイル名またはディレクトリ名を入力するリネーム確認モーダルダイアログ。
 */
import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { X, Type } from 'lucide-react'

/**
 * EN: Props for RenameModal component.
 * JA: RenameModal コンポーネントのプロパティ定義。
 */
interface Props {
  initialName: string
  onRename: (newName: string) => void
  onClose: () => void
  t: (key: string) => string
}

export default function RenameModal({ initialName, onRename, onClose, t }: Props) {
  const [name, setName] = useState(initialName)

  useEffect(() => {
    const handleEsc = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', handleEsc)
    return () => document.removeEventListener('keydown', handleEsc)
  }, [onClose])

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    if (name.trim() && name !== initialName) {
      onRename(name.trim())
    }
    onClose()
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-sm p-6 relative"
      >
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-400">
          <X size={18} />
        </button>
        
        <div className="flex items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-xl bg-pastel-blue/20 flex items-center justify-center text-blue-500">
            <Type size={20} />
          </div>
          <h2 className="text-lg font-black text-gray-800 dark:text-white">{t('files.rename_title')}</h2>
        </div>

        <form onSubmit={submit} className="space-y-4">
          <input
            autoFocus
            value={name}
            onChange={e => setName(e.target.value)}
            placeholder={t('files.rename_placeholder')}
            className="w-full px-4 py-3 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-semibold"
          />
          <div className="flex gap-3">
            <button type="button" onClick={onClose} className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 text-gray-500 font-bold hover:bg-gray-50 transition-colors">
              {t('common.cancel')}
            </button>
            <button type="submit" disabled={!name.trim() || name === initialName} className="flex-1 btn-puffy py-2.5 text-gray-700 font-bold disabled:opacity-50">
              {t('common.save')}
            </button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
