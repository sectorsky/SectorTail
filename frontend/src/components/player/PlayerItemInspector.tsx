'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Item inspector panel displaying complete item metadata, enchantments, and lore without truncation.
 * JA: 省略なしのアイテム名全文、エンチャント一覧、説明文、耐久値を表示する詳細インスペクターパネル。
 */

import React from 'react'
import { Sparkles, ShieldAlert, BookOpen, Layers } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { type ItemSummary } from '@/components/player/PlayerItemSlotGrid'
import PlayerItemIcon, { type IconLoadStatus } from '@/components/player/PlayerItemIcon'
import { getDurabilityInfo } from '@/lib/itemIconRenderer'

interface Props {
  item: ItemSummary | null
  serverId?: string | number
  onIconStatusChange?: (iconUrl: string, status: IconLoadStatus) => void
}

export default function PlayerItemInspector({ item, serverId, onIconStatusChange }: Props) {
  const { t } = useI18n()

  if (!item) {
    return (
      <div className="card-puffy p-4 border border-pastel-blue/20 dark:border-dream-border bg-pastel-blue/5 dark:bg-dream-surface/50 text-center text-xs text-gray-600 dark:text-gray-300 flex items-center justify-center gap-2 min-h-[90px]">
        <Layers size={16} className="text-pastel-blue/60 shrink-0" />
        <span>{t('player_detail.inspector_no_selection')}</span>
      </div>
    )
  }

  const cleanId = (item.item_id || item.raw_id || item.id).replace(/^minecraft:/, '')
  const fullId = item.item_id || item.raw_id || item.id
  const displayName = item.display_name || item.name || cleanId
  const durability = getDurabilityInfo(item.damage, item.max_damage)
  const remainingDurability =
    item.max_damage != null && item.damage != null ? Math.max(0, item.max_damage - item.damage) : null

  return (
    <div className="card-puffy p-4 border border-pastel-blue/30 dark:border-dream-border bg-white dark:bg-dream-surface space-y-3.5 shadow-sm">
      {/* EN: Item Header with enlarged icon and non-truncated name / JA: 拡大アイコンと全文折り返しアイテム名 */}
      <div className="flex items-start gap-3">
        <div className="relative w-14 h-14 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border bg-pastel-blue/10 dark:bg-black/20 p-2 shrink-0 flex items-center justify-center overflow-hidden">
          <PlayerItemIcon
            iconUrl={item.icon_url}
            displayName={displayName}
            size="lg"
            onStatusChange={onIconStatusChange}
            serverId={serverId}
            itemId={item.item_id || item.raw_id || item.id}
            renderHash={item.render_hash}
            iconCached={item.icon_cached}
            tintColor={item.tint_color}
          />

          {/* Glint Shimmer Effect */}
          {item.has_glint && (
            <div className="absolute inset-0 pointer-events-none bg-gradient-to-tr from-purple-500/20 via-pink-400/25 to-transparent animate-pulse" />
          )}

          {/* Count Badge */}
          {item.count > 1 && (
            <span className="absolute bottom-1 right-1.5 text-xs font-mono font-black text-white bg-black/60 px-1 rounded-md leading-tight">
              x{item.count}
            </span>
          )}

          {/* Durability Mini Bar on Icon */}
          {durability && (
            <div className="absolute bottom-0 left-0 right-0 h-1 bg-black/50">
              <div
                className="h-full transition-all"
                style={{
                  width: `${durability.percent}%`,
                  backgroundColor: durability.colorStyle,
                }}
              />
            </div>
          )}
        </div>

        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <h4 className="text-sm font-black text-gray-800 dark:text-white break-words leading-tight">
              {displayName}
            </h4>
            <span className="text-xs font-bold px-1.5 py-0.5 rounded-md bg-pastel-blue/15 text-blue-600 dark:text-dream-neon-blue shrink-0">
              {t('player_detail.slot_number', { slot: item.slot })}
            </span>
          </div>

          {/* Custom Anvil Name */}
          {item.custom_name && item.custom_name !== displayName && (
            <p className="text-xs italic text-pink-600 dark:text-dream-neon-pink break-words">
              &quot;{item.custom_name}&quot;
            </p>
          )}

          <p className="text-xs font-mono text-gray-600 dark:text-gray-300 break-all">{fullId}</p>
        </div>
      </div>

      {/* EN: Durability Bar / JA: 耐久値ゲージ */}
      {durability && remainingDurability != null && item.max_damage != null && (
        <div className="space-y-1 pt-1 border-t border-pastel-blue/10 dark:border-dream-border/40">
          <div className="flex justify-between text-xs font-bold text-gray-600 dark:text-gray-300">
            <span className="flex items-center gap-1">
              <ShieldAlert size={12} className="text-blue-600 dark:text-dream-neon-blue" />
              {t('player_detail.durability')}
            </span>
            <span className="font-mono">
              {t('player_detail.durability_ratio', {
                current: remainingDurability,
                max: item.max_damage,
              })}
              {' '}({durability.percent}%)
            </span>
          </div>
          <div className="h-1.5 rounded-full bg-black/10 dark:bg-white/10 overflow-hidden">
            <div
              className="h-full rounded-full transition-all"
              style={{
                width: `${durability.percent}%`,
                backgroundColor: durability.colorStyle,
              }}
            />
          </div>
        </div>
      )}

      {/* EN: Enchantments List / JA: 付与エンチャント一覧 */}
      {item.enchantments && item.enchantments.length > 0 && (
        <div className="space-y-1.5 pt-1 border-t border-pastel-blue/10 dark:border-dream-border/40">
          <span className="text-xs font-bold text-gray-600 dark:text-gray-300 flex items-center gap-1">
            <Sparkles size={12} className="text-blue-600 dark:text-dream-neon-blue" />
            {t('player_detail.enchantments')}
          </span>
          <div className="flex flex-wrap gap-1.5">
            {item.enchantments.map((ench, idx) => (
              <span
                key={idx}
                className="text-xs font-bold px-2 py-0.5 rounded-lg bg-pastel-blue/15 text-blue-600 dark:text-dream-neon-blue dark:bg-pastel-blue/20 border border-pastel-blue/30"
              >
                {ench.display_name || `${ench.id} ${ench.level}`}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* EN: Lore lines / JA: 説明文 (Lore) */}
      {item.lore && item.lore.length > 0 && (
        <div className="space-y-1 pt-1 border-t border-pastel-blue/10 dark:border-dream-border/40">
          <span className="text-xs font-bold text-gray-600 dark:text-gray-300 flex items-center gap-1">
            <BookOpen size={12} className="text-blue-600 dark:text-dream-neon-blue" />
            {t('player_detail.lore')}
          </span>
          <div className="p-2 rounded-xl bg-black/5 dark:bg-white/5 space-y-0.5">
            {item.lore.map((line, idx) => (
              <p key={idx} className="text-xs italic text-gray-600 dark:text-gray-300 break-words">
                {line}
              </p>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
