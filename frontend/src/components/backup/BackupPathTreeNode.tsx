'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Tree context and recursive tri-state node row component for BackupPathTree.
 * JA: BackupPathTree 向けの共有コンテキストおよび再帰的 3 状態ノード行コンポーネント。
 */

import { createContext, useContext, useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ChevronRight, FileText, Folder, FolderOpen } from 'lucide-react'

import { visibleBackupTreeItems } from '@/components/backup/backupPathUtils'
import { fileApi } from '@/lib/api'
import type { FileItem } from '@/types'

export type SelState = 'checked' | 'indeterminate' | 'unchecked'

export interface TreeCtxValue {
  selected: string[]
  disabled: boolean
  setSelected: (next: string[]) => void
  loadedMap: Map<string, FileItem[]>
  registerLoaded: (dirPath: string, items: FileItem[]) => void
  computeState: (item: FileItem) => SelState
  toggleNode: (item: FileItem) => void
}

export const TreeCtx = createContext<TreeCtxValue | null>(null)

export function useTreeCtx(): TreeCtxValue {
  const v = useContext(TreeCtx)
  if (!v) throw new Error('TreeCtx not provided')
  return v
}

export function PathNode({
  serverId,
  item,
  level,
  mode,
}: {
  item: FileItem
  level: number
  mode: 'include' | 'exclude'
  serverId: string
}) {
  const ctx = useTreeCtx()
  const [expanded, setExpanded] = useState(false)
  const [children, setChildren] = useState<FileItem[]>([])
  const [loaded, setLoaded] = useState(false)
  const checkboxRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    if (!expanded || !item.is_dir || loaded) return
    fileApi
      .list(serverId, item.path)
      .then((res) => {
        const items: FileItem[] = res.data.items || []
        setChildren(items)
        ctx.registerLoaded(item.path, items)
      })
      .finally(() => setLoaded(true))
  }, [expanded, item.is_dir, item.path, loaded, serverId, ctx])

  const state = ctx.computeState(item)
  const isChecked = state === 'checked'
  const isIndeterminate = state === 'indeterminate'

  useEffect(() => {
    if (checkboxRef.current) {
      checkboxRef.current.indeterminate = isIndeterminate
    }
  }, [isIndeterminate, isChecked])

  const badgeClass =
    mode === 'include'
      ? 'bg-pastel-pink/20 text-rose-500 dark:bg-pink-500/15 dark:text-pink-200'
      : 'bg-amber-100 text-amber-600 dark:bg-amber-500/15 dark:text-amber-200'

  const visibleChildren = visibleBackupTreeItems(children)

  return (
    <div>
      <div
        className="flex items-center gap-2 rounded-2xl px-2 py-2 text-sm text-gray-700 transition hover:bg-pastel-blue/10 dark:text-gray-200 dark:hover:bg-dream-surface"
        style={{ paddingLeft: `${level * 18 + 8}px` }}
      >
        {item.is_dir ? (
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="rounded-full p-1 hover:bg-white/70 dark:hover:bg-dream-bg"
          >
            <ChevronRight size={14} className={`transition-transform ${expanded ? 'rotate-90' : ''}`} />
          </button>
        ) : (
          <span className="w-6" />
        )}
        <label className="flex flex-1 items-center gap-2">
          <input
            ref={checkboxRef}
            type="checkbox"
            disabled={ctx.disabled}
            checked={isChecked}
            onChange={() => ctx.toggleNode(item)}
            className="h-4 w-4 accent-pink-500 disabled:cursor-not-allowed disabled:opacity-50"
            aria-checked={isIndeterminate ? 'mixed' : isChecked}
          />
          {item.is_dir ? (
            expanded ? (
              <FolderOpen size={15} className="text-yellow-400" />
            ) : (
              <Folder size={15} className="text-yellow-400" />
            )
          ) : (
            <FileText size={15} className="text-blue-400" />
          )}
          <span className="truncate">{item.name}</span>
        </label>
        <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${badgeClass}`}>
          {mode}
        </span>
      </div>
      <AnimatePresence initial={false}>
        {expanded && item.is_dir && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
          >
            {visibleChildren.map((child) => (
              <PathNode key={child.path} item={child} level={level + 1} serverId={serverId} mode={mode} />
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
