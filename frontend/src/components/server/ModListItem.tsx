'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: One installed mod or plugin. Updating is the visible action; everything else is in the "more actions" menu.
 * JA: 導入済みの Mod・プラグイン 1 件分の行。更新だけをボタンで見せ、ほかの操作は「そのほかの操作」にまとめる。
 */
import { DownloadCloud, ExternalLink, FileArchive, FileCode, Package, Power, PowerOff, RotateCcw, Trash2 } from 'lucide-react'
import ActionMenu, { type ActionMenuItem } from '@/components/ui/ActionMenu'
import { useI18n } from '@/contexts/I18nContext'
import { cn, formatBytes } from '@/lib/utils'
import type { InstalledMod, UpdateInfo } from '@/types/mods'

interface ModListItemProps {
  mod: InstalledMod
  selected: boolean
  updateInfo?: UpdateInfo
  canWrite: boolean
  canDelete: boolean
  onToggleSelect: () => void
  onUpdate: () => void
  onRollback: () => void
  onOpenConfig: () => void
  onToggleEnable: () => void
  onDelete: () => void
}

const STATUS_TONES: Record<string, string> = {
  enabled: 'bg-green-100 text-green-800 dark:bg-green-900/40 dark:text-green-300',
  disabled: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-dream-neon-yellow',
  old: 'bg-gray-100 text-gray-600 dark:bg-dream-bg dark:text-gray-300',
}

export default function ModListItem({
  mod, selected, updateInfo, canWrite, canDelete, onToggleSelect, onUpdate, onRollback, onOpenConfig, onToggleEnable, onDelete,
}: ModListItemProps) {
  const { t } = useI18n()
  const displayName = mod.name || mod.filename
  const hasUpdate = updateInfo?.status === 'update_available'
  const websiteUrl = String(updateInfo?.website_url || '')
  const officialPage = hasUpdate && updateInfo?.external_only && /^https?:\/\//i.test(websiteUrl) ? websiteUrl : null
  const enabled = mod.status === 'enabled'

  const actions: ActionMenuItem[] = [
    { key: 'config', label: t('api.mods.config_btn'), icon: FileCode, onSelect: onOpenConfig },
    {
      key: 'toggle',
      label: enabled ? t('api.mods.disable_btn') : t('api.mods.enable_btn'),
      icon: enabled ? PowerOff : Power,
      onSelect: onToggleEnable,
      hidden: !canWrite || mod.status === 'old',
    },
    { key: 'delete', label: t('api.mods.delete_btn'), icon: Trash2, onSelect: onDelete, danger: true, hidden: !canDelete },
  ]

  return (
    <div className={cn('flex flex-wrap items-center gap-x-3 gap-y-2.5 px-4 py-3.5 transition-colors sm:flex-nowrap', selected ? 'bg-pastel-blue/20 dark:bg-dream-bg/60' : 'hover:bg-pastel-blue/5 dark:hover:bg-white/5')}>
      <input
        type="checkbox"
        checked={selected}
        onChange={onToggleSelect}
        aria-label={t('mods.select_item', { name: displayName })}
        className="h-5 w-5 shrink-0 accent-blue-500"
      />
      {mod.icon ? (
        <img src={mod.icon} alt="" className="h-11 w-11 shrink-0 rounded-xl border border-pastel-blue/30 bg-gray-50 object-contain p-1 dark:border-dream-border dark:bg-black/20" />
      ) : (
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-pastel-blue/25 text-blue-600 dark:bg-dream-bg dark:text-dream-neon-blue">
          {mod.status === 'old' ? <FileArchive size={21} aria-hidden="true" /> : <Package size={21} aria-hidden="true" />}
        </span>
      )}

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <h3 className="max-w-full truncate text-base font-bold text-gray-800 dark:text-white" title={displayName}>{displayName}</h3>
          <span className={cn('whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-bold', STATUS_TONES[mod.status] ?? STATUS_TONES.old)}>
            {t(`api.mods.status_${mod.status}`)}
          </span>
          {updateInfo?.status === 'latest' && <span className="whitespace-nowrap text-xs font-bold text-gray-500 dark:text-gray-300">{t('api.mods.badge_latest')}</span>}
        </div>
        <p className="mt-0.5 truncate text-sm text-gray-600 dark:text-gray-300" title={mod.description || undefined}>
          {[mod.version && `v${mod.version}`, mod.authors?.length ? t('api.mods.by_author', { author: mod.authors.join(', ') }) : null, formatBytes(mod.size)]
            .filter(Boolean)
            .join(' ・ ')}
          {mod.description && <span className="text-gray-500 dark:text-gray-400"> — {mod.description}</span>}
        </p>
        {mod.name && <p className="truncate font-mono text-xs text-gray-500 dark:text-gray-400" title={mod.filename}>{mod.filename}</p>}
      </div>

      <div className="ml-auto flex shrink-0 items-center gap-2">
        {hasUpdate && canWrite && !updateInfo?.external_only && (
          <button type="button" onClick={onUpdate} className="btn-puffy inline-flex min-h-10 items-center gap-1.5 px-4 text-sm">
            <DownloadCloud size={16} aria-hidden="true" />
            {t('api.mods.badge_update', { version: updateInfo?.version ? String(updateInfo.version) : '' }).trim()}
          </button>
        )}
        {officialPage && canWrite && (
          <a href={officialPage} target="_blank" rel="noopener noreferrer" className="btn-plain inline-flex min-h-10 items-center gap-1.5 px-4 text-sm">
            <ExternalLink size={16} aria-hidden="true" />
            {t('mods.update_on_site')}
          </a>
        )}
        {mod.status === 'old' && canWrite && (
          <button type="button" onClick={onRollback} className="btn-plain inline-flex min-h-10 items-center gap-1.5 px-4 text-sm">
            <RotateCcw size={16} aria-hidden="true" />
            {t('api.mods.rollback_btn')}
          </button>
        )}
        <ActionMenu items={actions} label={t('mods.item_actions', { name: displayName })} />
      </div>
    </div>
  )
}
