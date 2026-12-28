'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Connects the settings search with the settings themselves: the chosen one is opened, scrolled to, and highlighted.
 * JA: 設定の検索と、それぞれの設定をつなぐ部品。選んだ設定を開き、その位置まで移動して目立たせる。
 */
import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import AdvancedSection from '@/components/ui/AdvancedSection'
import { cn } from '@/lib/utils'

const HIGHLIGHT_MS = 2400

interface SettingFocusValue {
  target: string | null
  focusSetting: (id: string) => void
  release: () => void
}

const SettingFocusContext = createContext<SettingFocusValue>({ target: null, focusSetting: () => undefined, release: () => undefined })

export function SettingFocusProvider({ children }: { children: ReactNode }) {
  const [target, setTarget] = useState<string | null>(null)
  const value = useMemo(() => ({ target, focusSetting: setTarget, release: () => setTarget(null) }), [target])
  return <SettingFocusContext.Provider value={value}>{children}</SettingFocusContext.Provider>
}

export function useSettingFocus() {
  return useContext(SettingFocusContext)
}

/** EN: Marks one setting so that the search can lead to it. JA: 検索から移動できるように、設定 1 件を囲む。 */
export function Setting({ id, children, className }: { id: string; children: ReactNode; className?: string }) {
  const { target, release } = useSettingFocus()
  const ref = useRef<HTMLDivElement>(null)
  const active = target === id

  useEffect(() => {
    if (!active) return
    // EN: A frame later, once the tab and the advanced area around it have been laid out.
    // JA: 切り替えたタブと、開いた「くわしい設定」の配置が決まってから移動する。
    const frame = window.requestAnimationFrame(() => {
      ref.current?.scrollIntoView({ block: 'center', behavior: 'smooth' })
      ref.current?.querySelector<HTMLElement>('input:not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled])')?.focus({ preventScroll: true })
    })
    const timer = window.setTimeout(release, HIGHLIGHT_MS)
    return () => {
      window.cancelAnimationFrame(frame)
      window.clearTimeout(timer)
    }
  }, [active, release])

  return (
    <div ref={ref} data-setting={id} className={cn('rounded-3xl transition-shadow duration-500', active && 'ring-4 ring-pastel-pink ring-offset-4 ring-offset-white dark:ring-dream-neon-pink dark:ring-offset-dream-surface', className)}>
      {children}
    </div>
  )
}

/**
 * EN: Leads to the setting named in the address, for links from other pages. Place it where the settings are loaded.
 * JA: 別の画面からのリンクのために、アドレスで指定された設定へ移動する。設定を読み込んだ後の位置に置く。
 */
export function FocusFromHash() {
  const { focusSetting } = useSettingFocus()
  useEffect(() => {
    const id = window.location.hash.slice(1)
    if (id) focusSetting(id)
  }, [focusSetting])
  return null
}

interface AdvancedSettingsProps {
  /** EN: IDs of the settings inside, which open this area when searched for. JA: 中にある設定の ID。検索で選ばれると、この部分を開く。 */
  ids: string[]
  contents: string[]
  title?: string
  forceOpen?: boolean
  children: ReactNode
}

export function AdvancedSettings({ ids, contents, title, forceOpen = false, children }: AdvancedSettingsProps) {
  const { target } = useSettingFocus()
  const [reached, setReached] = useState(false)
  const wanted = target !== null && ids.includes(target)
  // EN: Stay open after the highlight fades. JA: 目立たせる表示が終わっても、開いたままにする。
  useEffect(() => { if (wanted) setReached(true) }, [wanted])
  return <AdvancedSection title={title} contents={contents} forceOpen={forceOpen || wanted || reached}>{children}</AdvancedSection>
}
