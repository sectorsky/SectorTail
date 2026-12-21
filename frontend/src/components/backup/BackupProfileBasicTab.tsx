'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Basic configuration tab for BackupProfileModal featuring retention presets and format/compression tooltips.
 * JA: バックアップ保持プリセットおよび形式・圧縮方式ツールチップを備えた BackupProfileModal 基本設定タブ。
 */

import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { Sparkles } from 'lucide-react'

import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import type { BackupCompressionPreset } from '@/types'

export const BACKUP_MODAL_INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

const PRESETS: BackupCompressionPreset[] = ['none', 'low', 'medium', 'high', 'max']

export function BackupNumberField({
  value,
  onCommit,
  defaultValue = 0,
  min,
  max,
  className = BACKUP_MODAL_INPUT_CLS,
  helper,
  label,
  tooltip,
  inputMode = 'numeric',
}: {
  value: number
  onCommit: (next: number) => void
  defaultValue?: number
  min?: number
  max?: number
  className?: string
  helper?: string
  label?: string
  tooltip?: string
  inputMode?: 'numeric' | 'decimal'
}) {
  const [text, setText] = useState<string>(String(value))

  useEffect(() => {
    setText(String(value))
  }, [value])

  const handleChange = (raw: string) => {
    if (raw === '' || /^-?\d*\.?\d*$/.test(raw)) {
      setText(raw)
      const n = Number(raw)
      if (raw !== '' && !Number.isNaN(n)) onCommit(n)
    }
  }

  const handleBlur = () => {
    if (text === '' || text === '-' || text === '.') {
      setText(String(defaultValue))
      onCommit(defaultValue)
      return
    }
    const n = Number(text)
    if (Number.isNaN(n)) {
      setText(String(defaultValue))
      onCommit(defaultValue)
      return
    }
    let final = n
    if (typeof min === 'number' && final < min) final = min
    if (typeof max === 'number' && final > max) final = max
    setText(String(final))
    onCommit(final)
  }

  return (
    <label className="block">
      {label && (
        <span className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
          <span>{label}</span>
          {tooltip && <Tooltip text={tooltip} />}
        </span>
      )}
      <input
        type="text"
        inputMode={inputMode}
        value={text}
        onChange={(event) => handleChange(event.target.value)}
        onBlur={handleBlur}
        className={className}
      />
      {helper && <p className="mt-1 text-[11px] text-gray-400">{helper}</p>}
    </label>
  )
}

interface Props {
  name: string
  setName: (v: string) => void
  maxKeepCount: number
  setMaxKeepCount: (v: number) => void
  maxKeepBytes: number
  setMaxKeepBytes: (v: number) => void
  maxKeepDays: number
  setMaxKeepDays: (v: number) => void
  format: 'zip' | 'tar.gz' | '7z'
  setFormat: (v: 'zip' | 'tar.gz' | '7z') => void
  storagePath: string
  setStoragePath: (v: string) => void
  compressionMode: 'preset' | 'custom'
  setCompressionMode: (v: 'preset' | 'custom') => void
  compressionPreset: BackupCompressionPreset
  setCompressionPreset: (v: BackupCompressionPreset) => void
  compressionLevel: number
  setCompressionLevel: (v: number) => void
}

export default function BackupProfileBasicTab({
  name, setName,
  maxKeepCount, setMaxKeepCount, maxKeepBytes, setMaxKeepBytes, maxKeepDays, setMaxKeepDays,
  format, setFormat, storagePath, setStoragePath,
  compressionMode, setCompressionMode, compressionPreset, setCompressionPreset,
  compressionLevel, setCompressionLevel,
}: Props) {
  const { t } = useI18n()
  const unlimitedHelper = t('backup.unlimited_helper')

  const applyRetention = (count: number, gb: number, days: number) => {
    setMaxKeepCount(count)
    setMaxKeepBytes(gb)
    setMaxKeepDays(days)
  }

  return (
    <motion.div
      key="basic"
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="space-y-3 sm:space-y-4"
    >
      <label className="block">
        <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
          {t('backup.profile_name')}
        </span>
        <input
          required
          value={name}
          onChange={(event) => setName(event.target.value)}
          className={BACKUP_MODAL_INPUT_CLS}
          placeholder={t('backup.profile_name_placeholder')}
        />
      </label>

      <div className="space-y-2 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-3 dark:border-dream-border dark:bg-dream-bg/40">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-black text-gray-600 dark:text-gray-300">
            <Sparkles size={12} className="text-pastel-pink dark:text-dream-neon-pink" />
            <span>{t('backup.retention_presets_title')}</span>
            <Tooltip text={t('backup.tip_retention_rules')} />
          </span>
          <div className="flex flex-wrap gap-1.5">
            <button type="button" onClick={() => applyRetention(7, 0, 0)} className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
              {t('backup.retention_preset_7')}
            </button>
            <button type="button" onClick={() => applyRetention(0, 20, 30)} className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
              {t('backup.retention_preset_30d_20gb')}
            </button>
            <button type="button" onClick={() => applyRetention(0, 0, 0)} className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
              {t('backup.retention_preset_unlimited')}
            </button>
          </div>
        </div>
        <div className="grid grid-cols-3 gap-2 sm:gap-3">
          <BackupNumberField label={t('backup.max_count')} value={maxKeepCount} onCommit={setMaxKeepCount} min={0} helper={t('backup.retention_count_helper')} />
          <BackupNumberField label={t('backup.max_gb')} value={maxKeepBytes} onCommit={setMaxKeepBytes} min={0} helper={unlimitedHelper} />
          <BackupNumberField label={t('backup.max_days')} value={maxKeepDays} onCommit={setMaxKeepDays} min={0} helper={unlimitedHelper} />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 sm:gap-3">
        <label className="block">
          <span className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
            <span>{t('backup.format')}</span>
            <Tooltip text={t('backup.tip_archive_format')} />
          </span>
          <select value={format} onChange={(event) => setFormat(event.target.value as 'zip' | 'tar.gz' | '7z')} className={BACKUP_MODAL_INPUT_CLS}>
            <option value="zip">ZIP</option>
            <option value="tar.gz">TAR.GZ</option>
            <option value="7z">7Z</option>
          </select>
        </label>
        <label className="block">
          <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('backup.local_storage_path')}</span>
          <input value={storagePath} onChange={(event) => setStoragePath(event.target.value)} className={BACKUP_MODAL_INPUT_CLS} placeholder={t('backup.local_storage_path_placeholder')} />
        </label>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 sm:gap-3">
        <label className="block">
          <span className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-500 dark:text-gray-300">
            <span>{t('backup.compression_mode')}</span>
            <Tooltip text={t('backup.tip_compression_level')} />
          </span>
          <select value={compressionMode} onChange={(event) => setCompressionMode(event.target.value as 'preset' | 'custom')} className={BACKUP_MODAL_INPUT_CLS}>
            <option value="preset">{t('backup.compression_mode_preset')}</option>
            <option value="custom">{t('backup.compression_mode_custom')}</option>
          </select>
        </label>
        {compressionMode === 'preset' ? (
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('backup.compression')}</span>
            <select value={compressionPreset} onChange={(event) => setCompressionPreset(event.target.value as BackupCompressionPreset)} className={BACKUP_MODAL_INPUT_CLS}>
              {PRESETS.map((preset) => (
                <option key={preset} value={preset}>{t(`backup.compression_preset_${preset}`)}</option>
              ))}
            </select>
          </label>
        ) : (
          <label className="block">
            <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">{t('backup.compression_level')}</span>
            <div className="space-y-2 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-3 dark:border-dream-border dark:bg-dream-bg">
              <input type="range" min="0" max="9" value={compressionLevel} onChange={(event) => setCompressionLevel(Number(event.target.value))} className="w-full accent-pink-500" />
              <BackupNumberField value={compressionLevel} onCommit={setCompressionLevel} min={0} max={9} defaultValue={6} />
            </div>
          </label>
        )}
      </div>
    </motion.div>
  )
}
