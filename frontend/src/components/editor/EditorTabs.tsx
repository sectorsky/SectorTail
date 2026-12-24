'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Horizontal tab bar managing open files, bulk tab closure controls, and theme toggle.
 * JA: 開いているファイルタブの切り替え、他を閉じる・すべて閉じる操作、およびテーマ切替を提供するタブバー。
 */

import { ArrowLeft, FileText, Menu, Moon, Sun, X } from 'lucide-react'

import ActionMenu from '@/components/ui/ActionMenu'
import { useI18n } from '@/contexts/I18nContext'
import { EditorTab } from '@/hooks/useEditorState'
import { cn } from '@/lib/utils'

interface Props {
  tabs: EditorTab[]
  activePath: string | null
  onSelect: (path: string) => void
  onCloseRequest: (path: string) => void
  onCloseOthers: () => void
  onCloseAll: () => void
  onToggleSidebar: () => void
  onExit: () => void
  onToggleTheme: () => void
  isDark: boolean
}

export default function EditorTabs({
  tabs, activePath, onSelect, onCloseRequest, onCloseOthers, onCloseAll,
  onToggleSidebar, onExit, onToggleTheme, isDark,
}: Props) {
  const { t } = useI18n()

  return (
    <div className="flex items-center overflow-x-auto border-b border-pastel-blue/20 bg-gray-50 no-scrollbar dark:border-dream-border dark:bg-dream-bg">
      <div className="flex flex-shrink-0 items-center border-r border-pastel-blue/20 dark:border-dream-border">
        <button
          type="button"
          onClick={onExit}
          aria-label={t('editor.close_editor')}
          className="flex h-11 w-11 items-center justify-center text-gray-700 hover:bg-pastel-blue/20 dark:text-gray-100 dark:hover:bg-dream-surface"
          title={t('editor.close_editor')}
        >
          <ArrowLeft size={18} />
        </button>
        <button
          type="button"
          onClick={onToggleSidebar}
          aria-label={t('editor.toggle_sidebar')}
          className="flex h-11 w-11 items-center justify-center text-gray-700 hover:bg-pastel-blue/20 dark:text-gray-100 dark:hover:bg-dream-surface"
          title={t('editor.toggle_sidebar')}
        >
          <Menu size={18} />
        </button>
      </div>

      <div role="tablist" aria-label={t('editor.open_files')} className="flex flex-1 overflow-x-auto no-scrollbar">
        {tabs.map((tab) => {
          const isActive = tab.path === activePath
          return (
            <div
              key={tab.path}
              className={cn('flex shrink-0 items-center border-r border-pastel-blue/30 pr-1 dark:border-dream-border', isActive ? 'bg-white dark:bg-dream-surface' : 'hover:bg-white/60 dark:hover:bg-dream-surface/50')}
            >
              <button type="button" role="tab" aria-selected={isActive} title={tab.path} onClick={() => onSelect(tab.path)} className="flex min-h-11 max-w-52 items-center gap-2 pl-3.5 pr-1 text-sm font-bold">
                <FileText size={16} aria-hidden="true" className={cn('shrink-0', isActive ? 'text-blue-600 dark:text-dream-neon-blue' : 'text-gray-500 dark:text-gray-300')} />
                <span className={cn('truncate', isActive ? 'text-gray-900 dark:text-white' : 'text-gray-600 dark:text-gray-300')}>{tab.name}</span>
                {tab.isDirty && <span title={t('editor.unsaved')} className="h-2.5 w-2.5 shrink-0 rounded-full bg-rose-500"><span className="sr-only">{t('editor.unsaved')}</span></span>}
              </button>
              <button type="button" onClick={() => onCloseRequest(tab.path)} aria-label={t('editor.close_named', { name: tab.name })} className="flex h-9 w-8 items-center justify-center rounded-xl text-gray-500 hover:bg-pastel-blue/25 dark:text-gray-300 dark:hover:bg-dream-border">
                <X size={15} aria-hidden="true" />
              </button>
            </div>
          )
        })}
      </div>

      <div className="flex flex-shrink-0 items-center gap-1 border-l border-pastel-blue/20 px-1.5 dark:border-dream-border">
        {tabs.length > 0 && (
          <ActionMenu
            label={t('editor.tabs_menu')}
            className="border-transparent bg-transparent shadow-none"
            items={[
              { key: 'others', label: t('editor.close_others'), icon: X, onSelect: onCloseOthers, hidden: tabs.length < 2 },
              { key: 'all', label: t('editor.close_all'), icon: X, onSelect: onCloseAll },
            ]}
          />
        )}
        <button
          type="button"
          onClick={onToggleTheme}
          aria-label={isDark ? t('nav.light_mode') : t('nav.dark_mode')}
          className="flex h-11 w-11 items-center justify-center rounded-2xl text-gray-700 hover:bg-pastel-blue/20 dark:text-gray-100 dark:hover:bg-dream-surface"
          title={isDark ? t('nav.light_mode') : t('nav.dark_mode')}
        >
          {isDark ? <Sun size={18} /> : <Moon size={18} />}
        </button>
      </div>
    </div>
  )
}
