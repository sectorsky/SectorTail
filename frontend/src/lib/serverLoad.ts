// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Turns TPS and MSPT into one of three plain states. Minecraft aims for 20 ticks per second, which leaves at most
 *     50 ms per tick; below about 15 players notice the slowdown.
 * JA: TPS と MSPT を、分かりやすい 3 段階の状態に置き換える。Minecraft は 1 秒に 20 回の処理を目標とし、
 *     1 回に使えるのは 50 ミリ秒まで。15 を下回るあたりから、遊んでいる人が遅さに気づく。
 */
export type ServerLoadLevel = 'good' | 'busy' | 'heavy'

const GOOD_TPS = 18
const HEAVY_TPS = 15
const TICK_BUDGET_MS = 50

export function serverLoadLevel(tps: number | null | undefined, mspt: number | null | undefined): ServerLoadLevel | null {
  if (tps == null && mspt == null) return null
  if (tps != null && tps < HEAVY_TPS) return 'heavy'
  if ((tps != null && tps < GOOD_TPS) || (mspt != null && mspt > TICK_BUDGET_MS)) return 'busy'
  return 'good'
}

export const LOAD_LEVEL_TEXT: Record<ServerLoadLevel, string> = {
  good: 'text-emerald-700 dark:text-dream-neon-green',
  busy: 'text-amber-700 dark:text-dream-neon-yellow',
  heavy: 'text-red-600 dark:text-red-300',
}
