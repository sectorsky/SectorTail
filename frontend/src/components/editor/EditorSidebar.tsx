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
import { cn } from '@/lib/utils'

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
          <button
            type="button"
            aria-expanded={node.is_dir ? Boolean(node.isOpen) : undefined}
            aria-current={isSelected ? 'true' : undefined}
            onClick={() => (node.is_dir ? onToggleNode(node.path) : onOpenFile(node.path, node.name))}
            style={{ paddingLeft: `${depth * 14 + 8}px` }}
            className={cn('flex min-h-9 w-full items-center gap-1.5 rounded-xl pr-2 text-left text-sm font-semibold', isSelected ? 'bg-pastel-blue/40 text-gray-900 dark:bg-dream-neon-blue/20 dark:text-white' : 'text-gray-700 hover:bg-pastel-blue/15 dark:text-gray-200 dark:hover:bg-dream-bg')}
          >
            {node.is_dir ? (
              <>
                {node.isOpen ? <ChevronDown size={16} aria-hidden="true" className="shrink-0" /> : <ChevronRight size={16} aria-hidden="true" className="shrink-0" />}
                {node.isOpen ? <FolderOpen size={16} aria-hidden="true" className="shrink-0 text-amber-500" /> : <Folder size={16} aria-hidden="true" className="shrink-0 text-amber-500" />}
              </>
            ) : (
              <>
                <span className="w-4 shrink-0" />
                <FileText size={16} aria-hidden="true" className="shrink-0 text-blue-600 dark:text-dream-neon-blue" />
              </>
            )}
            <span className="truncate">{node.name}</span>
          </button>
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
                <button onClick={onExit} aria-label={t('editor.close_editor')} className="flex h-11 w-11 items-center justify-center rounded-2xl text-gray-700 hover:bg-pastel-blue/20 dark:text-gray-100 dark:hover:bg-dream-bg md:hidden" title={t('editor.close_editor')}>
                  <ArrowLeft size={16} />
                </button>
                <span className="text-base font-extrabold text-gray-800 dark:text-white">{t('files.title')}</span>
              </div>
              <button type="button" onClick={onClose} aria-label={t('common.close')} className="flex h-11 w-11 items-center justify-center rounded-2xl text-gray-700 hover:bg-pastel-blue/20 dark:text-gray-100 dark:hover:bg-dream-bg md:hidden">
                <X size={18} aria-hidden="true" />
              </button>
            </div>
            <div className="flex-1 min-h-0 overflow-y-auto p-2">
              {loading ? (
                <div className="py-10 text-center text-sm text-gray-600 dark:text-gray-300">{t('editor.loading')}</div>
              ) : tree.length === 0 ? (
                <div className="py-10 text-center text-sm text-gray-600 dark:text-gray-300">{t('editor.file_not_found')}</div>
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
