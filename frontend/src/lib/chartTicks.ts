// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Time axis ticks at round clock times of the display time zone, such as 18:00, instead of wherever data starts.
 * JA: 時刻軸の目盛りを、データの始まりではなく、表示するタイムゾーンの「18:00」のような区切りのよい時刻に置く。
 */
const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR
const STEPS = [MINUTE, 5 * MINUTE, 10 * MINUTE, 15 * MINUTE, 30 * MINUTE, HOUR, 2 * HOUR, 3 * HOUR, 6 * HOUR, 12 * HOUR, DAY, 2 * DAY, 7 * DAY, 14 * DAY, 30 * DAY, 90 * DAY]

export function timeTicks(start: number, end: number, offsetMinutes: number, maxTicks = 5): number[] {
  if (!(end > start)) return Number.isFinite(start) ? [start] : []
  const step = STEPS.find((size) => (end - start) / size <= maxTicks) ?? STEPS[STEPS.length - 1]
  const offset = offsetMinutes * MINUTE
  const first = Math.ceil((start + offset) / step) * step - offset
  const ticks: number[] = []
  for (let tick = first; tick <= end; tick += step) ticks.push(tick)
  return ticks
}
