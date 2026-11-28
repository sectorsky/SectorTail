'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal allowing instant execution of an existing backup profile for a server.
 * JA: サーバーに登録済みのバックアッププロファイルを即時実行するためのモーダル。
 */
import { motion } from 'framer-motion'
import { Archive, Play, X } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { BackupCompressionPreset, BackupProfile } from '@/types'

/**
 * EN: Props for BackupRunProfileModal component.
 * JA: BackupRunProfileModal コンポーネントのプロパティ定義。
 */
interface Props {
  profiles: BackupProfile[]
  onClose: () => void
  onRun: (profileId: string) => void
}

const normalizePreset = (preset?: BackupCompressionPreset) => preset === 'store' ? 'none' : (preset || 'medium')

export default function BackupRunProfileModal({ profiles, onClose, onRun }: Props) {
  const { t } = useI18n()

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm" onClick={(event) => event.target === event.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.92, y: 24 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.92, y: 24 }} className="card-puffy relative w-full max-w-xl p-6">
        <button onClick={onClose} className="absolute right-4 top-4 rounded-2xl p-2 text-gray-400 transition hover:bg-white/60 dark:hover:bg-dream-surface"><X size={18} /></button>
        <div className="mb-4 flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-3xl bg-gradient-to-br from-pastel-blue to-pastel-pink shadow-puffy"><Archive size={20} className="text-white" /></div>
          <div>
            <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('backup.select_profile_title')}</h2>
            <p className="text-sm text-gray-400">{t('backup.select_profile_desc')}</p>
          </div>
        </div>
        <div className="space-y-3">
          {profiles.map((profile) => (
            <motion.button key={profile.id} whileHover={{ y: -2, scale: 1.01 }} whileTap={{ scale: 0.98 }} onClick={() => onRun(profile.id)} className="flex min-h-16 w-full items-center justify-between rounded-[28px] border border-pastel-blue/30 bg-white/70 px-4 py-4 text-left transition hover:border-pastel-pink/50 dark:border-dream-border dark:bg-dream-surface/70">
              <div>
                <p className="font-black text-gray-700 dark:text-white">{profile.name}</p>
                <p className="text-xs text-gray-400">{profile.format} · {t(`backup.compression_preset_${normalizePreset(profile.compression_preset)}`)}</p>
              </div>
              <span className="rounded-2xl bg-gradient-to-r from-slate-700 via-fuchsia-500 to-sky-500 px-4 py-2 text-sm font-black text-white shadow-btn dark:from-dream-bg dark:via-dream-neon-pink dark:to-dream-neon-blue">
                <Play size={14} className="mr-1 inline" />{t('backup.run_now')}
              </span>
            </motion.button>
          ))}
          {profiles.length === 0 && <div className="rounded-[28px] border-2 border-dashed border-pastel-blue/30 px-4 py-10 text-center text-sm text-gray-400 dark:border-dream-border">{t('backup.no_profiles')}</div>}
        </div>
      </motion.div>
    </motion.div>
  )
}
