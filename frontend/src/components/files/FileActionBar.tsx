'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Bar shown at the bottom while files are selected. On phones it sits above the navigation bar.
 * JA: ファイルを選んでいる間、画面の下に表示する操作バー。スマホでは、下のナビゲーションの上に重ならないように置く。
 */
import { AnimatePresence, motion } from 'framer-motion'
import { X } from 'lucide-react'
import ActionMenu, { type ActionMenuItem } from '@/components/ui/ActionMenu'

interface Props {
  count: number
  /** EN: The first two are buttons, the others go into the menu. JA: 先頭の 2 つをボタンにし、残りはメニューに入れる。 */
  actions: ActionMenuItem[]
  onClear: () => void
  t: (key: string, params?: Record<string, string | number>) => string
}

export default function FileActionBar({ count, actions, onClear, t }: Props) {
  const visible = actions.filter((action) => !action.hidden)
  return (
    <AnimatePresence>
      {count > 0 && (
        <motion.div
          initial={{ y: 60, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: 60, opacity: 0 }}
          transition={{ type: 'spring', damping: 25, stiffness: 300 }}
          className="bottom-tabbar pointer-events-none fixed inset-x-0 z-30 flex justify-center px-3 lg:bottom-6 lg:left-64"
        >
          <div role="toolbar" aria-label={t('files.items_selected', { count })} className="card-puffy pointer-events-auto flex max-w-full items-center gap-2 rounded-3xl p-2.5">
            <button type="button" onClick={onClear} aria-label={t('files.clear_selection')} title={t('files.clear_selection')} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-gray-600 hover:bg-pastel-blue/20 dark:text-gray-200 dark:hover:bg-dream-border/50">
              <X size={18} aria-hidden="true" />
            </button>
            <span className="whitespace-nowrap pr-1 text-sm font-extrabold text-gray-800 dark:text-white">{t('files.items_selected', { count })}</span>
            {visible.slice(0, 2).map(({ key, label, icon: Icon, onSelect }) => (
              <button key={key} type="button" onClick={onSelect} aria-label={label} title={label} className="btn-plain inline-flex min-h-11 min-w-11 items-center justify-center gap-2 px-3 text-sm sm:px-4">
                {Icon && <Icon size={17} />} <span className="hidden sm:inline">{label}</span>
              </button>
            ))}
            <ActionMenu items={visible.slice(2)} />
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
