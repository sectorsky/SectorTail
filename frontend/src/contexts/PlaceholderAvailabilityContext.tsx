'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Shares which run context the edited automation provides, so nested placeholder pickers can follow its trigger.
 * JA: 編集中のオートメーションで得られる実行情報を共有し、配下の変数ピッカーをトリガーに連動させる。
 */

import { createContext, useContext } from 'react'

import type { ContextAvailability } from '@/lib/automation/types'
import type { DiscordPlaceholderContext, DiscordPlaceholderDef } from '@/types'

const PlaceholderAvailabilityContext = createContext<ContextAvailability | null>(null)

export const PlaceholderAvailabilityProvider = PlaceholderAvailabilityContext.Provider

/**
 * EN: "blocked" cannot be filled by the edited trigger; "unavailable" is merely empty on this screen.
 * JA: "blocked" は編集中のトリガーでは値を得られず、"unavailable" はこの用途で空文字になることを表す。
 */
export type PlaceholderStatus = 'available' | 'sometimes' | 'unavailable' | 'blocked'

/**
 * EN: Return a resolver combining the screen's context with the automation's run context, when provided.
 * JA: 画面の用途と（提供されている場合は）オートメーションの実行情報を合わせて可否を判定する関数を返す。
 */
export function usePlaceholderStatus(
  context: DiscordPlaceholderContext,
): (item: Pick<DiscordPlaceholderDef, 'available_in' | 'requires'>) => PlaceholderStatus {
  const availability = useContext(PlaceholderAvailabilityContext)
  return (item) => {
    if (!item.available_in.includes(context)) return 'unavailable'
    const level = availability && item.requires ? availability[item.requires] : 'always'
    if (level === 'none') return 'blocked'
    return level === 'sometimes' ? 'sometimes' : 'available'
  }
}
