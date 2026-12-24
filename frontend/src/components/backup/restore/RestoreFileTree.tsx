'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Searchable file tree for picking which parts of a backup are restored.
 * JA: 元に戻すファイルを選ぶための、検索できるツリー。
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { ChevronDown, ChevronRight, FileText, Folder, FolderOpen, Search } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'
import { filterTree, folderPathsOf, nodeState, type NodeState, type TreeNode } from '@/lib/restoreTree'
import { formatBytes } from '@/lib/utils'

const INITIAL_ROWS = 200

interface TreeProps {
  selected: Set<string>
  expanded: Set<string>
  expandAll: boolean
  onToggle: (node: TreeNode, checked: boolean) => void
  onExpand: (path: string) => void
}

function TriStateCheckbox({ state, label, onChange }: { state: NodeState; label: string; onChange: (checked: boolean) => void }) {
  const ref = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = state === 'partial'
  }, [state])
  return (
    <input
      ref={ref}
      type="checkbox"
      checked={state === 'all'}
      aria-checked={state === 'partial' ? 'mixed' : state === 'all'}
      aria-label={label}
      onChange={(event) => onChange(event.target.checked)}
      className="h-5 w-5 shrink-0 cursor-pointer accent-pink-500"
    />
  )
}

function Rows({ nodes, depth, ...tree }: TreeProps & { nodes: TreeNode[]; depth: number }) {
  const { t } = useI18n()
  // EN: Large folders draw their first rows only, so opening one does not freeze the page.
  // JA: 項目の多いフォルダは先頭だけを描画し、開いたときに画面が固まるのを防ぐ。
  const [showAll, setShowAll] = useState(false)
  const visible = showAll ? nodes : nodes.slice(0, INITIAL_ROWS)
  return (
    <ul>
      {visible.map((node) => {
        const open = node.is_dir && (tree.expandAll || tree.expanded.has(node.path))
        const FolderIcon = open ? FolderOpen : Folder
        return (
          <li key={node.path}>
            <div className="flex min-h-9 items-center gap-1.5 rounded-xl pr-2 text-sm text-gray-700 hover:bg-white/70 dark:text-gray-100 dark:hover:bg-dream-border/40" style={{ paddingLeft: `${depth * 16 + 2}px` }}>
              {node.is_dir ? (
                <button type="button" aria-expanded={open} aria-label={node.name} onClick={() => tree.onExpand(node.path)} className="flex h-9 w-7 shrink-0 items-center justify-center text-gray-500 dark:text-gray-300">
                  {open ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                </button>
              ) : <span className="w-7 shrink-0" />}
              <TriStateCheckbox state={nodeState(node, tree.selected)} label={node.path} onChange={(checked) => tree.onToggle(node, checked)} />
              {node.is_dir ? <FolderIcon size={16} aria-hidden="true" className="shrink-0 text-amber-500" /> : <FileText size={16} aria-hidden="true" className="shrink-0 text-gray-500 dark:text-gray-300" />}
              <span className="min-w-0 flex-1 truncate">{node.name}</span>
              {!node.is_dir && <span className="shrink-0 text-xs text-gray-500 dark:text-gray-300">{formatBytes(node.size)}</span>}
            </div>
            {open && <Rows nodes={node.children} depth={depth + 1} {...tree} />}
          </li>
        )
      })}
      {nodes.length > visible.length && (
        <li style={{ paddingLeft: `${depth * 16 + 36}px` }}>
          <button type="button" onClick={() => setShowAll(true)} className="min-h-9 text-sm font-bold text-blue-600 hover:underline dark:text-dream-neon-blue">
            {t('backup.preview_show_more', { count: nodes.length - visible.length })}
          </button>
        </li>
      )}
    </ul>
  )
}

interface Props {
  tree: TreeNode
  selected: Set<string>
  onChange: (selected: Set<string>) => void
}

export default function RestoreFileTree({ tree, selected, onChange }: Props) {
  const { t } = useI18n()
  const [query, setQuery] = useState('')
  const [expanded, setExpanded] = useState<Set<string>>(new Set())
  const trimmed = query.trim()
  const visible = useMemo(() => filterTree(tree, trimmed), [tree, trimmed])
  const chosen = useMemo(() => tree.leafPaths.filter((path) => selected.has(path)).length, [tree, selected])

  const toggle = (node: TreeNode, checked: boolean) => {
    const next = new Set(selected)
    for (const path of node.leafPaths) {
      if (checked) next.add(path)
      else next.delete(path)
    }
    onChange(next)
  }
  const expand = (path: string) => setExpanded((current) => {
    const next = new Set(current)
    if (!next.delete(path)) next.add(path)
    return next
  })

  return (
    <div className="space-y-2.5 rounded-3xl bg-pastel-blue/15 p-3 dark:bg-dream-bg/60 sm:p-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <label className="relative min-w-0 flex-1 basis-48">
          <span className="sr-only">{t('backup.preview_search_placeholder')}</span>
          <Search size={16} aria-hidden="true" className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500 dark:text-gray-300" />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t('backup.preview_search_placeholder')}
            className="min-h-11 w-full rounded-2xl border-2 border-pastel-blue/50 bg-white pl-10 pr-3 text-sm text-gray-800 outline-none focus:border-blue-400 dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
        </label>
        <div className="flex gap-4 text-sm font-bold">
          <button type="button" onClick={() => setExpanded(new Set(folderPathsOf(tree)))} className="min-h-9 text-blue-600 hover:underline dark:text-dream-neon-blue">{t('backup.preview_expand_all')}</button>
          <button type="button" onClick={() => setExpanded(new Set())} className="min-h-9 text-gray-600 hover:underline dark:text-gray-300">{t('backup.preview_collapse_all')}</button>
        </div>
      </div>
      <div className="custom-scrollbar max-h-72 overflow-y-auto">
        {visible && visible.children.length > 0
          ? <Rows nodes={visible.children} depth={0} selected={selected} expanded={expanded} expandAll={trimmed !== ''} onToggle={toggle} onExpand={expand} />
          : <p className="py-4 text-center text-sm text-gray-600 dark:text-gray-300">{t(trimmed ? 'backup.preview_no_match' : 'backup.preview_empty')}</p>}
      </div>
      <p className="text-sm font-bold text-gray-700 dark:text-gray-200">{t('backup.preview_selection_summary', { selected: chosen, total: tree.leafPaths.length })}</p>
    </div>
  )
}
