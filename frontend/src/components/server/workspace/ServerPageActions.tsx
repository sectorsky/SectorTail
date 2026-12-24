'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Lets the page of a server that is open add entries to the "more actions" menu in the frame around it. They
 *     leave the menu together with the page.
 * JA: 開いているサーバーの画面が、外側の枠にある「そのほかの操作」メニューへ項目を加えるための仕組み。画面を
 *     離れると、加えた項目も消える。
 */
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import type { ActionMenuItem } from '@/components/ui/ActionMenu'

const NONE: ActionMenuItem[] = []
const SetPageActions = createContext<((items: ActionMenuItem[]) => void) | null>(null)

/** EN: Hands the entries of the page inside to the frame. JA: 内側の画面が加えた項目を、枠へ渡す。 */
export function ServerPageActionsProvider({ children }: { children: (items: ActionMenuItem[]) => ReactNode }) {
  const [items, setItems] = useState(NONE)
  return <SetPageActions.Provider value={setItems}>{children(items)}</SetPageActions.Provider>
}

/** EN: Pass a memoized list, since a new one replaces the entries. JA: 新しい一覧を渡すたびに項目が入れ替わるため、メモ化したものを渡す。 */
export function useServerPageActions(items: ActionMenuItem[]): void {
  const setItems = useContext(SetPageActions)
  useEffect(() => {
    setItems?.(items)
    return () => setItems?.(NONE)
  }, [setItems, items])
}
