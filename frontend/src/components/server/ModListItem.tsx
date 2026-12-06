'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Installed mod list item rendering enable/disable toggles, update badges, and config links.
 * JA: 有効/無効トグル、アップデート通知バッジ、および設定リンクを備えたインストール済み MOD リスト行。
 */

import React from 'react'
import {
  Package,
  Trash2,
  Power,
  PowerOff,
  FileArchive,
  CheckSquare,
  Square,
  FileCode,
  RotateCcw,
  DownloadCloud,
  ExternalLink,
} from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { formatBytes } from '@/lib/utils'
import { InstalledMod, UpdateInfo } from '@/types/mods'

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

export default function ModListItem({
  mod,
  selected,
  updateInfo,
  canWrite,
  canDelete,
  onToggleSelect,
  onUpdate,
  onRollback,
  onOpenConfig,
  onToggleEnable,
  onDelete,
}: ModListItemProps) {
  const { t } = useI18n()
  const displayName = mod.name || mod.filename
  const displayAuthor = mod.authors && mod.authors.length > 0 ? mod.authors.join(', ') : null

  return (
    <div
      className={`p-3 md:p-4 flex flex-col md:flex-row md:items-center gap-3 md:gap-4 transition-colors ${
        selected ? 'bg-pastel-blue/15 dark:bg-dream-surface' : 'hover:bg-pastel-blue/5 dark:hover:bg-white/5'
      }`}
    >
      <div className="flex items-center gap-3 flex-1 min-w-0">
        <button
          type="button"
          onClick={onToggleSelect}
          className={`text-gray-400 hover:text-gray-600 ${selected ? 'text-blue-600 dark:text-dream-neon-blue' : ''}`}
        >
          {selected ? <CheckSquare size={18} /> : <Square size={18} />}
        </button>

        {/* EN: Mod icon preview or edition status placeholder. / JA: MOD アイコンまたは状態フォールバックアイコン表示。 */}
        {mod.icon ? (
          <img
            src={mod.icon}
            alt={displayName}
            className="w-10 h-10 rounded-xl object-contain bg-gray-50 dark:bg-black/20 border border-pastel-blue/20 dark:border-dream-border p-1 flex-shrink-0"
          />
        ) : (
          <div
            className={`w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 ${
              mod.status === 'enabled'
                ? 'bg-pastel-green/40 text-emerald-800 dark:bg-dream-neon-green/20 dark:text-dream-neon-green'
                : mod.status === 'old'
                ? 'bg-pastel-pink/40 text-rose-800 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink'
                : 'bg-pastel-blue/20 text-gray-500 dark:bg-dream-surface dark:text-gray-400'
            }`}
          >
            {mod.status === 'old' ? <FileArchive size={20} /> : <Package size={20} />}
          </div>
        )}

        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-bold text-gray-800 dark:text-gray-200 truncate max-w-full" title={displayName}>
              {displayName}
            </h3>
            {mod.version && (
              <span className="px-2 py-0.5 rounded-full bg-pastel-blue/20 text-blue-700 dark:bg-dream-surface dark:text-dream-neon-blue text-xs font-bold whitespace-nowrap">
                v{mod.version}
              </span>
            )}
            {updateInfo?.status === 'update_available' && (
              <span className="px-2 py-0.5 rounded-full bg-pastel-pink/40 text-rose-800 dark:bg-dream-neon-pink/20 dark:text-dream-neon-pink text-xs font-bold whitespace-nowrap">
                {t('api.mods.badge_update', { version: updateInfo.version ? String(updateInfo.version) : t('common.unknown') })}
              </span>
            )}
            {updateInfo?.status === 'latest' && (
              <span className="px-2 py-0.5 rounded-full bg-pastel-blue/20 text-blue-700 dark:bg-dream-surface dark:text-dream-neon-blue text-xs font-bold whitespace-nowrap">
                {t('api.mods.badge_latest')}
              </span>
            )}
          </div>

          <div className="text-xs text-gray-500 font-bold flex flex-wrap items-center gap-x-2 gap-y-0.5 mt-0.5">
            {mod.name && (
              <span className="max-w-xs truncate font-mono text-[11px] text-gray-400 md:max-w-md lg:max-w-lg" title={mod.filename}>
                {mod.filename}
              </span>
            )}
            {displayAuthor && <span>{t('api.mods.by_author', { author: displayAuthor })}</span>}
            <span>{formatBytes(mod.size)}</span>
            <span
              className={`md:hidden ${
                mod.status === 'enabled'
                  ? 'text-emerald-600 dark:text-dream-neon-green'
                  : mod.status === 'disabled'
                  ? 'text-amber-500 dark:text-dream-neon-yellow'
                  : 'text-gray-400'
              }`}
            >
              {t(`api.mods.status_${mod.status}`)}
            </span>
          </div>

          {mod.description && (
            <p className="text-[11px] text-gray-400 dark:text-gray-500 truncate mt-0.5" title={mod.description}>
              {mod.description}
            </p>
          )}
        </div>
      </div>

      {/* EN: Dedicated desktop status column aligned with table header. / JA: テーブル見出しと列幅を揃えたデスクトップ専用ステータス列。 */}
      <div className="hidden w-24 shrink-0 items-center md:flex">
        <span
          className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-bold ${
            mod.status === 'enabled'
              ? 'bg-pastel-green/30 text-emerald-700 dark:bg-dream-neon-green/15 dark:text-dream-neon-green'
              : mod.status === 'disabled'
              ? 'bg-amber-100/80 text-amber-700 dark:bg-amber-900/30 dark:text-dream-neon-yellow'
              : 'bg-gray-100 text-gray-500 dark:bg-dream-bg dark:text-gray-400'
          }`}
        >
          {t(`api.mods.status_${mod.status}`)}
        </span>
      </div>

      <div className="flex w-full flex-shrink-0 items-center justify-end gap-1 border-t border-pastel-blue/20 pt-2 dark:border-dream-border md:w-44 md:border-t-0 md:pt-0">
        {updateInfo?.status === 'update_available' && canWrite && (
          updateInfo.external_only ? (
            /^https?:\/\//i.test(String(updateInfo.website_url || '')) && (
              <a
                href={updateInfo.website_url}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-puffy p-2 text-rose-700 dark:text-rose-900"
                title={t('mods.open_official_page')}
              >
                <ExternalLink size={18} />
              </a>
            )
          ) : (
            <button
              type="button"
              onClick={onUpdate}
              className="btn-puffy p-2 text-rose-700 dark:text-rose-900"
              title={t('api.mods.update_btn')}
            >
              <DownloadCloud size={18} />
            </button>
          )
        )}
        {mod.status === 'old' && canWrite && (
          <button
            type="button"
            onClick={onRollback}
            className="btn-puffy p-2 text-rose-700 dark:text-rose-900"
            title={t('api.mods.rollback_btn')}
          >
            <RotateCcw size={18} />
          </button>
        )}
        <button
          type="button"
          onClick={onOpenConfig}
          className="btn-puffy p-2 text-gray-800 dark:text-gray-900"
          title={t('api.mods.config_btn')}
        >
          <FileCode size={18} />
        </button>
        {canWrite && (mod.status === 'enabled' || mod.status === 'disabled') && (
          <button
            type="button"
            onClick={onToggleEnable}
            className={`btn-puffy p-2 ${
              mod.status === 'enabled'
                ? 'text-emerald-700 dark:text-emerald-900'
                : 'text-amber-700 dark:text-amber-900'
            }`}
            title={mod.status === 'enabled' ? t('api.mods.disable_btn') : t('api.mods.enable_btn')}
          >
            {mod.status === 'enabled' ? <PowerOff size={18} /> : <Power size={18} />}
          </button>
        )}
        {canDelete && (
          <button
            type="button"
            onClick={onDelete}
            className="btn-puffy p-2 text-rose-700 dark:text-rose-900"
            title={t('api.mods.delete_btn')}
          >
            <Trash2 size={18} />
          </button>
        )}
      </div>
    </div>
  )
}
