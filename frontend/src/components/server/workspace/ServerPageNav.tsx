'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Links to every page of one server. On phones the two rows of tiles can be closed, and the device remembers it.
 * JA: 1 台のサーバーの全画面へのリンク。スマホでは 2 段のタイルを閉じることができ、その状態を端末に記憶する。
 */
import { useId, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import SectionNav, { type SectionNavItem } from '@/components/ui/SectionNav'
import { useI18n } from '@/contexts/I18nContext'
import { cn } from '@/lib/utils'

const STORAGE_KEY = 'sector-tail-server-pages-hidden'

function readHidden(): boolean {
  try {
    return window.localStorage.getItem(STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

export default function ServerPageNav({ items, active, label }: { items: SectionNavItem[]; active: string; label: string }) {
  const { t } = useI18n()
  const panelId = useId()
  const [hidden, setHidden] = useState(readHidden)
  const current = items.find((item) => item.key === active) ?? items[0]
  const CurrentIcon = current?.icon

  const change = (next: boolean) => {
    setHidden(next)
    try {
      if (next) window.localStorage.setItem(STORAGE_KEY, '1')
      else window.localStorage.removeItem(STORAGE_KEY)
    } catch {
      // EN: Without storage the choice lasts until the page is reloaded. JA: 保存できない環境では、再読み込みするまで有効とする。
    }
  }

  return (
    <>
      {/* EN: The row height is what moves. Once closed, "invisible" also takes the links out of the keyboard order.
          JA: 行の高さを変えて動かす。閉じたあとは invisible により、キーボードの移動先からもリンクを外す。 */}
      <div
        id={panelId}
        className={cn(
          'grid transition-[grid-template-rows,opacity,visibility] duration-300 ease-out motion-reduce:transition-none sm:transition-none',
          hidden ? 'grid-rows-[0fr] opacity-0 max-sm:invisible sm:grid-rows-[1fr] sm:opacity-100' : 'grid-rows-[1fr]',
        )}
      >
        <div className="min-h-0 min-w-0 overflow-hidden sm:overflow-visible">
          <div className="pb-2.5 sm:pb-0">
            <SectionNav fit="tiles" items={items} active={active} label={label} />
          </div>
        </div>
      </div>
      <button
        type="button"
        aria-expanded={!hidden}
        aria-controls={panelId}
        onClick={() => change(!hidden)}
        className="btn-plain flex min-h-11 w-full items-center gap-2.5 px-4 py-2 text-sm sm:hidden"
      >
        {hidden && CurrentIcon && <CurrentIcon size={18} className="shrink-0" />}
        {hidden && <span className="min-w-0 flex-1 truncate text-left">{current?.label}</span>}
        <span className={cn('inline-flex shrink-0 items-center gap-1.5 text-xs', !hidden && 'mx-auto')}>
          {t(hidden ? 'server_tabs.show' : 'server_tabs.hide')}
          <ChevronDown size={16} aria-hidden="true" className={cn('transition-transform duration-300 motion-reduce:transition-none', !hidden && 'rotate-180')} />
        </span>
      </button>
    </>
  )
}
