'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One-click backup target presets applying recommended server targets, world-only, or configs/mods subsets.
 * JA: 推奨対象一括適用・ワールドのみ・設定/MOD のみの 1 クリックバックアップ対象プリセットバー。
 */

import { useState } from 'react'
import { Sparkles } from 'lucide-react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { backupApi } from '@/lib/api'
import type { FileItem } from '@/types'

const CONFIG_AND_MOD_NAMES = new Set([
  'server.properties',
  'ops.json',
  'whitelist.json',
  'allowlist.json',
  'permissions.json',
  'bukkit.yml',
  'spigot.yml',
  'config',
  'plugins',
  'mods',
  'datapacks',
  'behavior_packs',
  'resource_packs',
])

const WORLD_NAMES = new Set(['world', 'world_nether', 'world_the_end', 'worlds'])

export default function BackupPathPresetBar({
  serverId,
  visibleRoots,
  disabled,
  onApply,
}: {
  serverId: string
  visibleRoots: FileItem[]
  disabled: boolean
  onApply: (paths: string[]) => void
}) {
  const { t } = useI18n()
  const [loadingRec, setLoadingRec] = useState(false)

  const handleApplyRecommended = async () => {
    if (loadingRec || disabled) return
    setLoadingRec(true)
    try {
      const res = await backupApi.recommendedTargets(serverId)
      const targets = Array.isArray(res.data?.targets) ? (res.data.targets as string[]) : []
      if (targets.length === 0) {
        toast.error(t('backup.target_preset_none_found'))
        return
      }
      onApply(targets)
      toast.success(t('backup.target_preset_applied', { count: targets.length }))
    } catch {
      toast.error(t('backup.target_preset_fetch_error'))
    } finally {
      setLoadingRec(false)
    }
  }

  const applyFilter = (matcher: (item: FileItem) => boolean) => {
    if (disabled) return
    const matched = visibleRoots.filter(matcher).map((item) => item.path)
    if (matched.length === 0) {
      toast.error(t('backup.target_preset_none_found'))
      return
    }
    onApply(matched)
    toast.success(t('backup.target_preset_applied', { count: matched.length }))
  }

  const chipCls =
    'rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[10.5px] font-bold text-gray-700 transition hover:bg-pastel-blue/20 disabled:cursor-not-allowed disabled:opacity-45 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200'

  return (
    <div className="flex flex-wrap items-center gap-1.5 rounded-2xl border border-pastel-blue/30 bg-pastel-blue/5 p-2 dark:border-dream-border dark:bg-dream-bg/40">
      <span className="inline-flex items-center gap-1 px-1 text-[10.5px] font-black text-gray-600 dark:text-gray-300">
        <Sparkles size={11} className="text-pastel-pink dark:text-dream-neon-pink" />
        <span>{t('backup.target_presets_label')}</span>
      </span>
      <button
        type="button"
        disabled={disabled || loadingRec}
        onClick={() => void handleApplyRecommended()}
        className={chipCls}
      >
        {loadingRec ? t('common.loading') : t('backup.target_preset_recommended')}
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={() =>
          applyFilter(
            (item) =>
              item.is_dir &&
              (WORLD_NAMES.has(item.name.toLowerCase()) ||
                item.name.toLowerCase().startsWith('level-')),
          )
        }
        className={chipCls}
      >
        {t('backup.target_preset_world_only')}
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={() => applyFilter((item) => CONFIG_AND_MOD_NAMES.has(item.name.toLowerCase()))}
        className={chipCls}
      >
        {t('backup.target_preset_configs_mods')}
      </button>
    </div>
  )
}
