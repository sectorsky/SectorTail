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
}: {
  item: FileItem
  level: number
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

  const visibleChildren = visibleBackupTreeItems(children)

  return (
    <div>
      <div
        className="flex min-h-10 items-center gap-1.5 rounded-xl px-2 text-sm text-gray-700 hover:bg-pastel-blue/15 dark:text-gray-100 dark:hover:bg-dream-border/40"
        style={{ paddingLeft: `${level * 18 + 8}px` }}
      >
        {item.is_dir ? (
          <button
            type="button"
            aria-expanded={expanded}
            aria-label={item.name}
            onClick={() => setExpanded((v) => !v)}
            className="flex h-9 w-7 shrink-0 items-center justify-center text-gray-500 dark:text-gray-300"
          >
            <ChevronRight size={16} className={`transition-transform ${expanded ? 'rotate-90' : ''}`} />
          </button>
        ) : (
          <span className="w-7 shrink-0" />
        )}
        <label className="flex min-h-10 min-w-0 flex-1 cursor-pointer items-center gap-2">
          <input
            ref={checkboxRef}
            type="checkbox"
            disabled={ctx.disabled}
            checked={isChecked}
            onChange={() => ctx.toggleNode(item)}
            className="h-5 w-5 shrink-0 accent-pink-500 disabled:cursor-not-allowed disabled:opacity-50"
            aria-checked={isIndeterminate ? 'mixed' : isChecked}
          />
          {item.is_dir ? (
            expanded ? (
              <FolderOpen size={16} className="shrink-0 text-amber-500" />
            ) : (
              <Folder size={16} className="shrink-0 text-amber-500" />
            )
          ) : (
            <FileText size={16} className="shrink-0 text-gray-500 dark:text-gray-300" />
          )}
          <span className="truncate">{item.name}</span>
        </label>
      </div>
      <AnimatePresence initial={false}>
        {expanded && item.is_dir && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
          >
            {visibleChildren.map((child) => (
              <PathNode key={child.path} item={child} level={level + 1} serverId={serverId} />
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
