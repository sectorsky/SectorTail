// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Rules for where a backup is saved: which settings belong together, what is wrong with them, and how to fix it.
 * JA: バックアップを保存する場所のルール。設定の組み合わせ、問題点、その直し方をまとめる。
 */
import type { BackupProfile, BackupStorageTarget, BackupWriteMode } from '@/types'

export type BackupLocation = 'local' | 'both' | 'external'
export type LocationProblem = 'no_place' | 'format' | 'order' | 'no_direct_place'

export interface LocationSettings {
  location: BackupLocation
  writeMode: BackupWriteMode
  format: string
  targets: BackupStorageTarget[]
  /** EN: Types that can be written directly; null while unknown. JA: 直接書き込める種別。まだ分からない間は null。 */
  directTypes: ReadonlySet<string> | null
}

export function parseTargets(raw: string | undefined): BackupStorageTarget[] {
  try {
    const parsed = JSON.parse(raw || '[]')
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export function locationOf(profile: BackupProfile | null | undefined, targets: BackupStorageTarget[]): BackupLocation {
  if (profile?.keep_local === false) return 'external'
  return targets.some((target) => target.is_enabled) ? 'both' : 'local'
}

const inOrder = (targets: BackupStorageTarget[]) => [...targets].sort((a, b) => a.priority - b.priority || a.name.localeCompare(b.name))
const renumber = (targets: BackupStorageTarget[]) => targets.map((target, index) => ({ ...target, priority: index + 1 }))

export function enabledPlaces(targets: BackupStorageTarget[]): BackupStorageTarget[] {
  return inOrder(targets).filter((target) => target.is_enabled)
}

/** EN: What keeps these settings from being saved, most basic first. JA: この設定を保存できない理由。基本的なものから順に返す。 */
export function locationProblems({ location, writeMode, format, targets, directTypes }: LocationSettings): LocationProblem[] {
  if (location !== 'external') return []
  const places = enabledPlaces(targets)
  if (places.length === 0) return ['no_place']
  if (writeMode !== 'direct') return []
  const problems: LocationProblem[] = format === '7z' ? ['format'] : []
  if (directTypes) {
    if (!places.some((place) => directTypes.has(place.storage_type))) problems.push('no_direct_place')
    else if (!directTypes.has(places[0].storage_type)) problems.push('order')
  }
  return problems
}

/** EN: Moves places that cannot be written directly behind the ones that can. JA: 直接書き込めない場所を、書き込める場所の後ろへ回す。 */
export function directPlacesFirst(targets: BackupStorageTarget[], directTypes: ReadonlySet<string> | null): BackupStorageTarget[] {
  if (!directTypes) return targets
  const sorted = inOrder(targets)
  const rank = (target: BackupStorageTarget) => (directTypes.has(target.storage_type) ? 0 : 1)
  return renumber(sorted.sort((a, b) => rank(a) - rank(b) || a.priority - b.priority))
}

/** EN: The place that is written directly and then supplies the others. JA: 直接書き込み、残りへの中継元になる場所。 */
export function relaySourceId({ location, writeMode, targets, directTypes }: LocationSettings): string | null {
  if (location !== 'external' || writeMode !== 'direct') return null
  const places = enabledPlaces(targets)
  if (places.length < 2) return null
  return places.find((place) => !directTypes || directTypes.has(place.storage_type))?.id ?? null
}

/** EN: Switches places back on when they are needed again but all are off. JA: 場所が再び必要になったとき、すべてオフならオンに戻す。 */
export function placesFor(location: BackupLocation, targets: BackupStorageTarget[]): BackupStorageTarget[] {
  if (location === 'local' || targets.some((target) => target.is_enabled)) return targets
  return targets.map((target) => ({ ...target, is_enabled: true }))
}

/** EN: What to store: with "local only" the places stay registered but are switched off. JA: 保存する内容。「ローカルだけ」では、登録を残したままオフにする。 */
export function placesToSave(location: BackupLocation, targets: BackupStorageTarget[]): BackupStorageTarget[] {
  return location === 'local' ? targets.map((target) => ({ ...target, is_enabled: false })) : targets
}
