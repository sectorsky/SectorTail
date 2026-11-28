'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Two-step selector coordinating server category and application choices across forms.
 * JA: サーバー種別（カテゴリ）からアプリケーションへの2段階選択を統括するセレクターコンポーネント。
 */

import { useEffect, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import type { ServerCategory, ServerType } from '@/types'
import {
  SERVER_CATEGORIES,
  SERVER_TYPES_BY_CATEGORY,
  getCategoryByServerType,
  getDefaultServerTypeForCategory,
} from '@/lib/serverTypes'
import { getDefaultServerIcon } from '@/lib/serverIcon'
import { cn, SERVER_TYPE_COLORS } from '@/lib/utils'

export interface ServerCategoryAppSelectorProps {
  /**
   * EN: Currently selected server_type ('vanilla', 'paper', etc.).
   * JA: 現在選択されているサーバー種別キー（'vanilla'、'paper' 等）。
   */
  value: string
  /**
   * EN: Callback invoked when server_type changes.
   * JA: サーバー種別が変更された際に呼び出されるコールバック。
   */
  onChange: (nextServerType: ServerType) => void
  /**
   * EN: Whether inputs are disabled.
   * JA: 入力を無効化するかどうか。
   */
  disabled?: boolean
  /**
   * EN: Flag indicating Termux environment where Bedrock servers are unsupported.
   * JA: Bedrock サーバーが非対応となる Termux 環境フラグ。
   */
  isTermux?: boolean
  /**
   * EN: Translation key for category label.
   * JA: 第1段階カテゴリラベルの翻訳キー（既定: 'servers.server_category'）。
   */
  categoryLabelKey?: string
  /**
   * EN: Translation key for application label.
   * JA: 第2段階アプリケーションラベルの翻訳キー（既定: 'servers.server_application'）。
   */
  applicationLabelKey?: string
  /**
   * EN: Visual variant for modal or settings layout.
   * JA: モーダル用または設定画面用の表示スタイル種別。
   */
  variant?: 'compact' | 'settings'
  /**
   * EN: Whether to render description badge for selected application.
   * JA: 選択中アプリケーションのアイコンおよび説明バッジを描画するかどうか。
   */
  showDescription?: boolean
}

const COMPACT_SELECT_CLS =
  'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-800 dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm shadow-sm transition-colors disabled:opacity-50'

const SETTINGS_SELECT_CLS =
  'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-white dark:bg-dream-surface text-gray-800 dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm shadow-sm transition-colors disabled:opacity-50'

export default function ServerCategoryAppSelector({
  value,
  onChange,
  disabled = false,
  isTermux = false,
  categoryLabelKey = 'servers.server_category',
  applicationLabelKey = 'servers.server_application',
  variant = 'compact',
  showDescription = true,
}: ServerCategoryAppSelectorProps) {
  const { t } = useI18n()
  const normalizedValue = (value || 'vanilla').trim().toLowerCase()
  const [selectedCategory, setSelectedCategory] = useState<ServerCategory>(() =>
    getCategoryByServerType(normalizedValue),
  )

  // 外部 (自動検出・初期ロード等) で server_type が変化した場合に第1段階カテゴリを連動
  useEffect(() => {
    const mapped = getCategoryByServerType(normalizedValue)
    setSelectedCategory(mapped)
  }, [normalizedValue])

  const availableApps = SERVER_TYPES_BY_CATEGORY[selectedCategory] || SERVER_TYPES_BY_CATEGORY.official
  const selectCls = variant === 'settings' ? SETTINGS_SELECT_CLS : COMPACT_SELECT_CLS
  const labelCls =
    variant === 'settings'
      ? 'block text-sm font-bold text-gray-700 dark:text-white mb-1'
      : 'text-xs font-bold text-gray-500 dark:text-gray-400 mb-1 block'

  const handleCategoryChange = (nextCategory: ServerCategory) => {
    setSelectedCategory(nextCategory)
    const defaultApp = getDefaultServerTypeForCategory(nextCategory, { isTermux })
    onChange(defaultApp)
  }

  const appLabel = t(`server.type.${normalizedValue}`) || normalizedValue
  const categoryLabel = t(`server.category.${selectedCategory}`) || selectedCategory
  const categoryDescKey = `server.category_description.${selectedCategory}`
  const rawCatDesc = t(categoryDescKey)
  const categoryDesc = rawCatDesc !== categoryDescKey ? rawCatDesc : ''
  const descKey = `server.description.${normalizedValue}`
  const rawDesc = t(descKey)
  const appDesc = rawDesc !== descKey ? rawDesc : ''

  return (
    <div className="space-y-2.5">
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className={labelCls}>{t(categoryLabelKey)}</label>
          <select
            value={selectedCategory}
            disabled={disabled}
            onChange={(e) => handleCategoryChange(e.target.value as ServerCategory)}
            className={selectCls}
          >
            {SERVER_CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {t(`server.category.${cat}`) || cat}
              </option>
            ))}
          </select>
          {categoryDesc && (
            <p className="text-[11px] text-gray-500 dark:text-gray-400 mt-1 truncate" title={categoryDesc}>
              {categoryDesc}
            </p>
          )}
        </div>

        <div>
          <label className={labelCls}>{t(applicationLabelKey)}</label>
          <select
            value={availableApps.includes(normalizedValue as ServerType) ? normalizedValue : availableApps[0]}
            disabled={disabled}
            onChange={(e) => onChange(e.target.value as ServerType)}
            className={selectCls}
          >
            {availableApps.map((appType) => (
              <option
                key={appType}
                value={appType}
                disabled={appType === 'bedrock' && isTermux}
              >
                {t(`server.type.${appType}`) || appType}
              </option>
            ))}
          </select>
        </div>
      </div>

      {showDescription && (
        <div className="flex items-center gap-3 px-3 py-2 rounded-2xl bg-gradient-to-r from-pastel-blue/15 via-pastel-purple/10 to-pastel-pink/15 dark:from-dream-surface dark:via-dream-bg dark:to-dream-surface border border-pastel-blue/30 dark:border-dream-border shadow-sm">
          <img
            src={getDefaultServerIcon(normalizedValue)}
            alt={appLabel}
            width={32}
            height={32}
            className="w-8 h-8 rounded-xl shrink-0 object-contain"
          />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-white/80 dark:bg-dream-bg text-gray-600 dark:text-gray-300 border border-pastel-blue/30 dark:border-dream-border">
                {categoryLabel}
              </span>
              <span
                className={cn(
                  'text-[11px] font-bold px-2 py-0.5 rounded-full',
                  SERVER_TYPE_COLORS[normalizedValue] || 'bg-pastel-blue/20 text-gray-700 dark:text-gray-200',
                )}
              >
                {appLabel}
              </span>
            </div>
            {appDesc && (
              <p className="text-xs text-gray-600 dark:text-gray-300 mt-0.5 truncate" title={appDesc}>
                {appDesc}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
