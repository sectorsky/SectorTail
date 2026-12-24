// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure layout transformation helpers for reordering, toggling, resizing, and presetting dashboard widgets.
 * JA: ダッシュボードウィジェットの並べ替え・表示切替・幅切替・プリセット生成を行う純粋ヘルパー関数群。
 */

import {
  DashboardCatalogItem,
  DashboardLayoutItem,
  DashboardPresetId,
  DashboardWidgetId,
} from '@/types'

export const PRESET_ACTIVE_WIDGETS: Record<DashboardPresetId, DashboardWidgetId[]> = {
  home: ['triage', 'live_servers', 'away_digest', 'next_steps'],
  cockpit: ['triage', 'kpi_host', 'live_servers', 'backup_schedule', 'activity_timeline', 'quick_actions'],
  monitoring: ['triage', 'kpi_host', 'live_servers', 'online_players', 'storage_breakdown', 'port_map'],
  minimal: ['triage', 'kpi_host', 'live_servers'],
  all: [
    'triage',
    'live_servers',
    'away_digest',
    'next_steps',
    'kpi_host',
    'backup_schedule',
    'activity_timeline',
    'quick_actions',
    'online_players',
    'storage_breakdown',
    'services_host',
    'port_map',
  ],
}

/**
 * EN: Swap an enabled widget with its previous (-1) or next (+1) enabled neighbor while keeping hidden slots intact.
 * JA: 非表示アイテムの位置に影響を与えず、有効ウィジェット配列内で前後隣接アイテムと順番を入れ替える。
 */
export function moveEnabledWidget(
  items: DashboardLayoutItem[],
  id: DashboardWidgetId,
  delta: -1 | 1,
): DashboardLayoutItem[] {
  const enabledIndices = items.reduce<number[]>((acc, item, idx) => {
    if (item.enabled) acc.push(idx)
    return acc
  }, [])
  const pos = enabledIndices.findIndex((idx) => items[idx].id === id)
  const nextPos = pos + delta
  if (pos < 0 || nextPos < 0 || nextPos >= enabledIndices.length) return items
  const next = [...items]
  const fromIdx = enabledIndices[pos]
  const toIdx = enabledIndices[nextPos]
  ;[next[fromIdx], next[toIdx]] = [next[toIdx], next[fromIdx]]
  return next
}

/**
 * EN: Relocate a dragged enabled widget onto a target enabled widget position cleanly.
 * JA: ドラッグ元の有効ウィジェットをドロップ先の有効ウィジェット位置へ移動する。
 */
export function reorderEnabledWidgets(
  items: DashboardLayoutItem[],
  draggedId: DashboardWidgetId,
  targetId: DashboardWidgetId,
): DashboardLayoutItem[] {
  const enabledIndices = items.reduce<number[]>((acc, item, idx) => {
    if (item.enabled) acc.push(idx)
    return acc
  }, [])
  const srcPos = enabledIndices.findIndex((idx) => items[idx].id === draggedId)
  const tgtPos = enabledIndices.findIndex((idx) => items[idx].id === targetId)
  if (srcPos < 0 || tgtPos < 0 || srcPos === tgtPos) return items
  const enabledItems = enabledIndices.map((idx) => items[idx])
  const [moved] = enabledItems.splice(srcPos, 1)
  enabledItems.splice(tgtPos, 0, moved)
  const next = [...items]
  enabledIndices.forEach((slotIdx, idx) => {
    next[slotIdx] = enabledItems[idx]
  })
  return next
}

/**
 * EN: Construct a full ordered layout array matching a named dashboard preset using catalog defaults.
 * JA: カタログ既定幅を参照しながら、指定プリセット ID に対応した全ウィジェット配列を生成する。
 */
export function buildPresetDraftLayout(
  presetId: DashboardPresetId,
  catalog: DashboardCatalogItem[],
): DashboardLayoutItem[] {
  const orderIds = PRESET_ACTIVE_WIDGETS[presetId] ?? PRESET_ACTIVE_WIDGETS.home
  const widthById = new Map(catalog.map((c) => [c.id, c.default_width]))
  const seen = new Set<DashboardWidgetId>()
  const next: DashboardLayoutItem[] = []
  for (const wid of orderIds) {
    seen.add(wid)
    next.push({ id: wid, enabled: true, width: widthById.get(wid) ?? 'full' })
  }
  for (const item of catalog) {
    if (!seen.has(item.id)) {
      next.push({ id: item.id, enabled: false, width: item.default_width })
    }
  }
  return next
}
