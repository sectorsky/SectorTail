'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Horizontal tab bar managing open files, bulk tab closure controls, and theme toggle.
 * JA: 開いているファイルタブの切り替え、他を閉じる・すべて閉じる操作、およびテーマ切替を提供するタブバー。
 */

import { ArrowLeft, FileText, Menu, Moon, Sun, X } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { EditorTab } from '@/hooks/useEditorState'

interface Props {
  tabs: EditorTab[]
  activePath: string | null
  onSelect: (path: string) => void
  onCloseRequest: (path: string) => void
  onCloseOthers?: () => void
  onCloseAll?: () => void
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
          className="p-2.5 text-gray-500 transition-colors hover:bg-gray-200 dark:hover:bg-dream-surface"
          title={t('editor.close_editor')}
        >
          <ArrowLeft size={18} />
        </button>
        <button
          type="button"
          onClick={onToggleSidebar}
          className="p-2.5 text-gray-500 transition-colors hover:bg-gray-200 dark:hover:bg-dream-surface"
          title={t('editor.toggle_sidebar')}
        >
          <Menu size={18} />
        </button>
      </div>

      <div className="flex flex-1 overflow-x-auto no-scrollbar">
        {tabs.map((tab) => {
          const isActive = tab.path === activePath
          return (
            <div
              key={tab.path}
              onClick={() => onSelect(tab.path)}
              className={`group flex min-w-[120px] max-w-[200px] cursor-pointer select-none items-center gap-2 border-r border-pastel-blue/20 px-4 py-2.5 transition-colors dark:border-dream-border ${
                isActive
                  ? 'border-t-2 border-t-pastel-pink bg-white dark:bg-dream-surface'
                  : 'border-t-2 border-t-transparent bg-gray-50 hover:bg-gray-100 dark:bg-dream-bg dark:hover:bg-dream-surface/50'
              }`}
            >
              <FileText size={14} className={`flex-shrink-0 ${isActive ? 'text-blue-500' : 'text-gray-400'}`} />
              <span className={`min-w-0 flex-1 truncate text-xs font-bold ${isActive ? 'text-gray-800 dark:text-white' : 'text-gray-500'}`}>
                {tab.name}
              </span>
              <div className="flex h-5 w-5 flex-shrink-0 items-center justify-center">
                {tab.isDirty ? <div className="h-2 w-2 rounded-full bg-pastel-pink group-hover:hidden" /> : null}
                <button
                  type="button"
                  onClick={(e) => { e.stopPropagation(); onCloseRequest(tab.path) }}
                  aria-label={t('common.close')}
                  className={`rounded-md p-0.5 text-gray-400 transition-colors hover:bg-gray-200 hover:text-gray-800 dark:hover:bg-gray-700 dark:hover:text-white ${
                    tab.isDirty ? 'hidden group-hover:block' : 'opacity-100 sm:opacity-0 sm:group-hover:opacity-100'
                  }`}
                >
                  <X size={12} />
                </button>
              </div>
            </div>
          )
        })}
      </div>

      <div className="flex flex-shrink-0 items-center gap-1 border-l border-pastel-blue/20 px-1.5 dark:border-dream-border">
        {tabs.length > 1 && onCloseOthers && (
          <button
            type="button"
            onClick={onCloseOthers}
            className="rounded-lg px-2 py-1 text-[11px] font-bold text-gray-500 hover:bg-gray-200 dark:text-gray-300 dark:hover:bg-dream-surface"
          >
            {t('editor.close_others')}
          </button>
        )}
        {tabs.length > 0 && onCloseAll && (
          <button
            type="button"
            onClick={onCloseAll}
            className="rounded-lg px-2 py-1 text-[11px] font-bold text-gray-500 hover:bg-gray-200 dark:text-gray-300 dark:hover:bg-dream-surface"
          >
            {t('editor.close_all')}
          </button>
        )}
        <button
          type="button"
          onClick={onToggleTheme}
          className="rounded-xl p-2.5 text-gray-500 transition-colors hover:bg-gray-200 dark:hover:bg-dream-surface"
          title={isDark ? t('nav.light_mode') : t('nav.dark_mode')}
        >
          {isDark ? <Sun size={16} className="text-yellow-400" /> : <Moon size={16} className="text-blue-400" />}
        </button>
      </div>
    </div>
  )
}
