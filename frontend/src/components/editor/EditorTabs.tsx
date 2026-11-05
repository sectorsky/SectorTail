'use client'

/**
 * EN: Horizontal tab bar managing open files, active tab selection, and dirty indicators.
 * JA: 開いているファイル、アクティブタブ選択、および未保存インジケーターを管理するタブバー。
 */
import { X, FileText, Menu, ArrowLeft, Sun, Moon } from 'lucide-react'
import { EditorTab } from '@/hooks/useEditorState'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Props for EditorTabs component.
 * JA: EditorTabs コンポーネントのプロパティ定義。
 */
interface Props {
  tabs: EditorTab[]
  activePath: string | null
  onSelect: (path: string) => void
  onCloseRequest: (path: string) => void
  onToggleSidebar: () => void
  onExit: () => void
  onToggleTheme: () => void
  isDark: boolean
}

export default function EditorTabs({ tabs, activePath, onSelect, onCloseRequest, onToggleSidebar, onExit, onToggleTheme, isDark }: Props) {
  const { t } = useI18n()

  return (
    <div className="flex items-center bg-gray-50 dark:bg-dream-bg border-b border-pastel-blue/20 dark:border-dream-border overflow-x-auto no-scrollbar">
      <div className="flex items-center border-r border-pastel-blue/20 dark:border-dream-border flex-shrink-0">
        <button
          onClick={onExit}
          className="p-2.5 text-gray-500 hover:bg-gray-200 dark:hover:bg-dream-surface transition-colors"
          title={t('editor.close_editor')}
        >
          <ArrowLeft size={18} />
        </button>
        <button
          onClick={onToggleSidebar}
          className="p-2.5 text-gray-500 hover:bg-gray-200 dark:hover:bg-dream-surface transition-colors"
        >
          <Menu size={18} />
        </button>
      </div>

      <div className="flex flex-1 overflow-x-auto no-scrollbar">
        {tabs.map(tab => {
          const isActive = tab.path === activePath
          return (
            <div
              key={tab.path}
              onClick={() => onSelect(tab.path)}
              className={`group flex items-center gap-2 px-4 py-2.5 min-w-[120px] max-w-[200px] border-r border-pastel-blue/20 dark:border-dream-border cursor-pointer transition-colors select-none ${
                isActive ? 'bg-white dark:bg-dream-surface border-t-2 border-t-pastel-pink' : 'bg-gray-50 dark:bg-dream-bg hover:bg-gray-100 dark:hover:bg-dream-surface/50 border-t-2 border-t-transparent'
              }`}
            >
              <FileText size={14} className={`flex-shrink-0 ${isActive ? 'text-blue-500' : 'text-gray-400'}`} />
              <span className={`text-xs font-bold flex-1 min-w-0 truncate ${isActive ? 'text-gray-800 dark:text-white' : 'text-gray-500'}`}>
                {tab.name}
              </span>
              
              <div className="flex items-center justify-center w-5 h-5 flex-shrink-0">
                {tab.isDirty ? (
                  <div className="w-2 h-2 rounded-full bg-pastel-pink group-hover:hidden" />
                ) : null}
                <button
                  onClick={(e) => { e.stopPropagation(); onCloseRequest(tab.path) }}
                  className={`p-0.5 rounded-md hover:bg-gray-200 dark:hover:bg-gray-700 text-gray-400 hover:text-gray-800 dark:hover:text-white transition-colors ${tab.isDirty ? 'hidden group-hover:block' : 'opacity-100 sm:opacity-0 sm:group-hover:opacity-100'}`}
                >
                  <X size={12} />
                </button>
              </div>
            </div>
          )
        })}
      </div>

      {/* EN: Theme toggle button. JA: テーマ切り替えボタン。 */}
      <div className="flex items-center border-l border-pastel-blue/20 dark:border-dream-border flex-shrink-0 px-1">
        <button
          onClick={onToggleTheme}
          className="p-2.5 text-gray-500 hover:bg-gray-200 dark:hover:bg-dream-surface transition-colors rounded-xl"
          title={isDark ? t('nav.light_mode') : t('nav.dark_mode')}
        >
          {isDark ? <Sun size={16} className="text-yellow-400" /> : <Moon size={16} className="text-blue-400" />}
        </button>
      </div>
    </div>
  )
}
