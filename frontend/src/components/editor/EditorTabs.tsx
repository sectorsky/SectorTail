import { motion } from 'framer-motion'
import { X, FileText, Menu } from 'lucide-react'
import { EditorTab } from '@/hooks/useEditorState'

interface Props {
  tabs: EditorTab[]
  activePath: string | null
  onSelect: (path: string) => void
  onClose: (path: string) => void
  onToggleSidebar: () => void
}

export default function EditorTabs({ tabs, activePath, onSelect, onClose, onToggleSidebar }: Props) {
  return (
    <div className="flex items-center bg-gray-50 dark:bg-dream-bg border-b border-pastel-blue/20 dark:border-dream-border overflow-x-auto no-scrollbar">
      <button
        onClick={onToggleSidebar}
        className="p-2.5 text-gray-500 hover:bg-gray-200 dark:hover:bg-dream-surface transition-colors flex-shrink-0 border-r border-pastel-blue/20 dark:border-dream-border"
      >
        <Menu size={18} />
      </button>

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
              <FileText size={14} className={isActive ? 'text-blue-500' : 'text-gray-400'} />
              <span className={`text-xs font-bold truncate flex-1 ${isActive ? 'text-gray-800 dark:text-white' : 'text-gray-500'}`}>
                {tab.name}
              </span>
              
              <div className="flex items-center justify-center w-5 h-5">
                {tab.isDirty ? (
                  <div className="w-2 h-2 rounded-full bg-pastel-pink group-hover:hidden" />
                ) : null}
                <button
                  onClick={(e) => { e.stopPropagation(); onClose(tab.path) }}
                  className={`p-0.5 rounded-md hover:bg-gray-200 dark:hover:bg-gray-700 text-gray-400 hover:text-gray-800 dark:hover:text-white transition-colors ${tab.isDirty ? 'hidden group-hover:block' : 'opacity-0 group-hover:opacity-100'}`}
                >
                  <X size={12} />
                </button>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}