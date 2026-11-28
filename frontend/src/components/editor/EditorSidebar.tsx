'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Collapsible file tree sidebar for the file editor view.
 * JA: ファイルエディタ画面用の折りたたみ可能なファイルツリーサイドバー。
 */
import { motion, AnimatePresence } from 'framer-motion'
import { Folder, FolderOpen, FileText, ChevronRight, ChevronDown, X, ArrowLeft } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { TreeNode } from '@/hooks/useFileTree'

/**
 * EN: Props for EditorSidebar component.
 * JA: EditorSidebar コンポーネントのプロパティ定義。
 */
interface Props {
  isOpen: boolean
  onClose: () => void
  tree: TreeNode[]
  loading: boolean
  onToggleNode: (path: string) => void
  onOpenFile: (path: string, name: string) => void
  activePath: string | null
  onExit: () => void
}

export default function EditorSidebar({ isOpen, onClose, tree, loading, onToggleNode, onOpenFile, activePath, onExit }: Props) {
  const { t } = useI18n()

  const renderTree = (nodes: TreeNode[], depth = 0) => {
    return nodes.map(node => {
      const isSelected = node.path === activePath
      return (
        <div key={node.path}>
          <div
            className={`flex items-center gap-1.5 py-1.5 px-2 rounded-lg cursor-pointer transition-colors ${
              isSelected ? 'bg-pastel-blue/20 text-blue-700 dark:text-blue-300' : 'hover:bg-gray-100 dark:hover:bg-dream-surface text-gray-600 dark:text-gray-300'
            }`}
            style={{ paddingLeft: `${depth * 12 + 8}px` }}
            onClick={() => node.is_dir ? onToggleNode(node.path) : onOpenFile(node.path, node.name)}
          >
            {node.is_dir ? (
              <>
                {node.isOpen ? <ChevronDown size={14} className="text-gray-400 flex-shrink-0" /> : <ChevronRight size={14} className="text-gray-400 flex-shrink-0" />}
                {node.isOpen ? <FolderOpen size={14} className="text-yellow-400 flex-shrink-0" /> : <Folder size={14} className="text-yellow-400 flex-shrink-0" />}
              </>
            ) : (
              <>
                <span className="w-3.5 flex-shrink-0" />
                <FileText size={14} className="text-blue-400 flex-shrink-0" />
              </>
            )}
            <span className="text-xs font-semibold truncate select-none">{node.name}</span>
          </div>
          {node.is_dir && node.isOpen && node.children && (
            <div>{renderTree(node.children, depth + 1)}</div>
          )}
        </div>
      )
    })
  }

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          <motion.div
            initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 bg-black/20 z-40 md:hidden"
            onClick={onClose}
          />
          <motion.div
            initial={{ x: '-100%' }} animate={{ x: 0 }} exit={{ x: '-100%' }}
            transition={{ type: 'spring', damping: 25, stiffness: 300 }}
            className="fixed md:static top-0 left-0 h-full w-64 shrink-0 xl:w-72 bg-white/90 dark:bg-dream-surface/90 backdrop-blur-md border-r border-pastel-blue/20 dark:border-dream-border z-50 flex flex-col shadow-2xl md:shadow-none pb-[max(16px,env(safe-area-inset-bottom))]"
          >
            <div className="flex shrink-0 items-center justify-between px-4 py-3 border-b border-pastel-blue/20 dark:border-dream-border">
              <div className="flex items-center gap-2">
                <button onClick={onExit} className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-500 transition-colors md:hidden" title={t('editor.close_editor')}>
                  <ArrowLeft size={16} />
                </button>
                <span className="font-black text-sm text-gray-700 dark:text-white uppercase tracking-wider">Explorer</span>
              </div>
              <button onClick={onClose} className="p-1 rounded-lg hover:bg-gray-100 dark:hover:bg-dream-bg md:hidden">
                <X size={16} className="text-gray-500" />
              </button>
            </div>
            <div className="flex-1 min-h-0 overflow-y-auto p-2">
              {loading ? (
                <div className="text-center py-10 text-xs text-gray-400">{t('editor.loading')}</div>
              ) : tree.length === 0 ? (
                <div className="text-center py-10 text-xs text-gray-400">{t('editor.file_not_found')}</div>
              ) : (
                renderTree(tree)
              )}
            </div>
          </motion.div>
        </>
      )}
    </AnimatePresence>
  )
}
