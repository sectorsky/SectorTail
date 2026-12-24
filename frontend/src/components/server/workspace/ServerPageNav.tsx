'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Links to every page of one server. On phones the two rows of tiles can be closed, and the device remembers it.
 * JA: 1 台のサーバーの全画面へのリンク。スマホでは 2 段のタイルを閉じることができ、その状態を端末に記憶する。
 */
import { useId, useState } from 'react'
import { ChevronDown, ChevronUp } from 'lucide-react'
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
      <div id={panelId} className={cn(hidden && 'hidden sm:block')}>
        <SectionNav fit="tiles" items={items} active={active} label={label} />
      </div>
      <div className="sm:hidden">
        {!hidden ? (
          <button
            type="button"
            aria-expanded
            aria-controls={panelId}
            onClick={() => change(true)}
            className="-mb-1.5 mt-1 flex min-h-9 w-full items-center justify-center gap-1.5 rounded-xl text-xs font-bold text-gray-600 dark:text-gray-200"
          >
            <ChevronUp size={16} aria-hidden="true" /> {t('server_tabs.hide')}
          </button>
        ) : (
          <button
            type="button"
            aria-expanded={false}
            aria-controls={panelId}
            onClick={() => change(false)}
            className="flex min-h-11 w-full items-center gap-2.5 rounded-2xl bg-pastel-blue/20 px-3.5 text-left text-sm font-extrabold text-gray-800 dark:bg-dream-bg/60 dark:text-white"
          >
            {CurrentIcon && <CurrentIcon size={18} className="shrink-0" />}
            <span className="min-w-0 flex-1 truncate">{current?.label}</span>
            <span className="inline-flex shrink-0 items-center gap-1 text-xs font-bold text-gray-600 dark:text-gray-200">
              {t('server_tabs.show')} <ChevronDown size={16} aria-hidden="true" />
            </span>
          </button>
        )}
      </div>
    </>
  )
}
