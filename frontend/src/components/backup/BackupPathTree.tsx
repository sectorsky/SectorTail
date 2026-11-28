'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: File tree component for selecting included and excluded backup paths with tri-state selection.
 * JA: 3状態チェックボックスを備えたバックアップ対象および除外対象パス選択ファイルツリーコンポーネント。
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, ChevronRight, FileText, Folder, FolderOpen, Sparkles, Trash2, X } from 'lucide-react'

import {
  classifySelectedPaths,
  dedupeBackupPaths,
  hasGlobMagic,
  isHiddenForBackupTree,
  matchRootGlob,
  visibleBackupTreeItems,
} from '@/components/backup/backupPathUtils'
import { useI18n } from '@/contexts/I18nContext'
import { fileApi } from '@/lib/api'
import { FileItem } from '@/types'

interface Props {
  serverId: string
  mode: 'include' | 'exclude'
  selected: string[]
  onChange: (paths: string[]) => void
  /**
   * EN: Optional disabled state preventing path toggles or cleanup edits.
   * JA: パスのチェック変更や整理操作を無効化する任意フラグ。
   */
  disabled?: boolean
}

type SelState = 'checked' | 'indeterminate' | 'unchecked'

interface TreeCtxValue {
  selected: string[]
  disabled: boolean
  setSelected: (next: string[]) => void
  loadedMap: Map<string, FileItem[]>
  registerLoaded: (dirPath: string, items: FileItem[]) => void
  computeState: (item: FileItem) => SelState
  toggleNode: (item: FileItem) => void
}

const TreeCtx = createContext<TreeCtxValue | null>(null)
const useTreeCtx = (): TreeCtxValue => {
  const v = useContext(TreeCtx)
  if (!v) throw new Error('TreeCtx not provided')
  return v
}

/**
 * EN: Determines whether a path is a strict descendant of an ancestor path.
 * JA: パスが祖先パスの真の子孫であるかを判定します（'/' 区切り）。
 */
function isDescendantOf(path: string, anc: string): boolean {
  if (!anc) return false
  return path.startsWith(anc + '/')
}

/**
 * EN: Expands an ancestor directory into loaded children while excluding target path.
 * JA: 祖先ディレクトリを展開し、対象パスを除外した兄弟要素リストへと置換します。
 */
function expandAncestorExcluding(
  selected: string[],
  ancestorPath: string,
  targetPath: string,
  loadedMap: Map<string, FileItem[]>,
): string[] {
  const result = selected.filter((p) => p !== ancestorPath)
  const expand = (dirPath: string) => {
    const children = loadedMap.get(dirPath)
    if (!children || children.length === 0) {
      // EN: When children have not been loaded yet, omit unexpanded branches rather than guessing stale entries.
      // JA: 子要素が未ロードの場合は安全側に倒し、未展開ブランチを追加せず解除扱いとする。
      return
    }
    for (const c of children) {
      if (isHiddenForBackupTree(c)) continue
      if (c.path === targetPath) continue
      if (targetPath.startsWith(c.path + '/')) {
        expand(c.path)
      } else {
        result.push(c.path)
      }
    }
  }
  expand(ancestorPath)
  return result
}

/**
 * EN: Interactive tri-state file tree component for backup include/exclude target configuration.
 * JA: バックアップの対象および除外パスを3状態チェックボックスで選択するインタラクティブツリーコンポーネント。
 */
export default function BackupPathTree(props: Props) {
  const { serverId, mode, selected: rawSelected, onChange, disabled = false } = props
  const [roots, setRoots] = useState<FileItem[]>([])
  const [loading, setLoading] = useState(true)
  const [rootsReady, setRootsReady] = useState(false)
  // EN: Cache fetched directory children keyed by relative path for tri-state and sibling expansion.
  // JA: 3状態判定および兄弟展開のため、展開済みディレクトリの直下要素を相対パス単位でキャッシュする。
  const [loadedMap, setLoadedMap] = useState<Map<string, FileItem[]>>(() => new Map())
  const { t } = useI18n()

  // EN: Fetch root directory entries only when the target server identifier changes.
  // JA: 対象サーバー ID が変更されたときのみルート直下のファイル一覧を取得する。
  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setRootsReady(false)
    setLoadedMap(new Map())
    fileApi
      .list(serverId)
      .then((res) => {
        if (cancelled) return
        setRoots(res.data.items || [])
        setRootsReady(true)
      })
      .catch(() => {
        if (cancelled) return
        setRoots([])
        setRootsReady(false)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [serverId])

  useEffect(() => {
    setLoadedMap((prev) => {
      const next = new Map(prev)
      next.set('', roots)
      return next
    })
  }, [roots])

  const registerLoaded = useCallback((dirPath: string, items: FileItem[]) => {
    setLoadedMap((prev) => {
      const next = new Map(prev)
      next.set(dirPath, items)
      return next
    })
  }, [])

  const visibleRoots = useMemo(() => visibleBackupTreeItems(roots), [roots])

  const {
    normalized: normalizedSelected,
    matched: matchedPaths,
    unmatched: unmatchedPaths,
  } = useMemo(
    () => classifySelectedPaths(rawSelected, visibleRoots, loadedMap, rootsReady),
    [rawSelected, visibleRoots, loadedMap, rootsReady],
  )

  const computeState = useCallback(
    (item: FileItem): SelState => {
      if (normalizedSelected.includes(item.path)) return 'checked'
      for (const s of normalizedSelected) {
        if (isDescendantOf(item.path, s)) return 'checked'
      }
      if (!item.is_dir) return 'unchecked'
      const children = loadedMap.get(item.path)
      if (!children || children.length === 0) {
        const hasDescendant = normalizedSelected.some((s) => isDescendantOf(s, item.path))
        return hasDescendant ? 'indeterminate' : 'unchecked'
      }
      let allChecked = true
      let anyChecked = false
      let visibleCount = 0
      for (const c of children) {
        if (isHiddenForBackupTree(c)) continue
        visibleCount += 1
        const s = computeState(c)
        if (s === 'checked') {
          anyChecked = true
        } else if (s === 'indeterminate') {
          anyChecked = true
          allChecked = false
        } else {
          allChecked = false
        }
      }
      if (visibleCount === 0) return 'unchecked'
      if (allChecked) return 'checked'
      if (anyChecked) return 'indeterminate'
      return 'unchecked'
    },
    [normalizedSelected, loadedMap],
  )

  const toggleNode = useCallback(
    (item: FileItem) => {
      if (disabled || isHiddenForBackupTree(item)) return
      const state = computeState(item)
      if (state === 'checked') {
        if (normalizedSelected.includes(item.path)) {
          const next = normalizedSelected.filter(
            (p) => p !== item.path && !isDescendantOf(p, item.path),
          )
          onChange(next)
          return
        }
        const ancestor = normalizedSelected.find((p) => isDescendantOf(item.path, p))
        if (ancestor) {
          const next = expandAncestorExcluding(normalizedSelected, ancestor, item.path, loadedMap)
          onChange(next)
          return
        }
        const next = normalizedSelected.filter(
          (p) => p !== item.path && !isDescendantOf(p, item.path),
        )
        onChange(next)
      } else {
        const filtered = normalizedSelected.filter(
          (p) => p !== item.path && !isDescendantOf(p, item.path),
        )
        const coveredByAncestor = filtered.some((p) => isDescendantOf(item.path, p))
        if (coveredByAncestor) {
          onChange(filtered)
          return
        }
        onChange([...filtered, item.path])
      }
    },
    [disabled, normalizedSelected, loadedMap, computeState, onChange],
  )

  const handleClearAll = useCallback(() => {
    if (disabled) return
    onChange([])
  }, [disabled, onChange])

  const handleRemoveUnmatched = useCallback(
    (target: string) => {
      if (disabled) return
      onChange(normalizedSelected.filter((p) => p !== target))
    },
    [disabled, normalizedSelected, onChange],
  )

  const handleRemoveAllUnmatched = useCallback(() => {
    if (disabled) return
    const unmatchedSet = new Set(unmatchedPaths)
    onChange(normalizedSelected.filter((p) => !unmatchedSet.has(p)))
  }, [disabled, normalizedSelected, onChange, unmatchedPaths])

  const handleExpandGlob = useCallback(
    (pattern: string) => {
      if (disabled) return
      const expanded = matchRootGlob(pattern, visibleRoots)
      if (expanded.length === 0) return
      const withoutPattern = normalizedSelected.filter((p) => p !== pattern)
      const merged = dedupeBackupPaths([...withoutPattern, ...expanded])
      // EN: Collapse redundant descendants already covered by a parent directory entry.
      // JA: 親ディレクトリ展開結果に包含される子孫パスを取り除き、重複選択を防止する。
      const compacted = merged.filter(
        (candidate) => !merged.some((other) => other !== candidate && isDescendantOf(candidate, other)),
      )
      onChange(compacted)
    },
    [disabled, normalizedSelected, onChange, visibleRoots],
  )

  const ctxValue = useMemo<TreeCtxValue>(
    () => ({
      selected: normalizedSelected,
      disabled,
      setSelected: onChange,
      loadedMap,
      registerLoaded,
      computeState,
      toggleNode,
    }),
    [normalizedSelected, disabled, onChange, loadedMap, registerLoaded, computeState, toggleNode],
  )

  const headerText =
    mode === 'include' ? t('backup.target_hint_include') : t('backup.target_hint_exclude')
  const emptyHint =
    mode === 'include'
      ? t('backup.target_empty_full_backup_include')
      : t('backup.target_empty_full_backup_exclude')

  return (
    <TreeCtx.Provider value={ctxValue}>
      <div className="space-y-2 rounded-[28px] border border-pastel-blue/30 bg-white/60 p-4 dark:border-dream-border dark:bg-dream-surface/70">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-sm font-black text-gray-700 dark:text-white">
              {mode === 'include' ? t('backup.include_paths') : t('backup.exclude_paths')}
            </p>
            <p className="text-xs text-gray-400 dark:text-gray-300">{headerText}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {normalizedSelected.length > 0 && (
              <button
                type="button"
                disabled={disabled}
                onClick={handleClearAll}
                className="inline-flex items-center gap-1 rounded-full border border-pastel-blue/40 bg-white/80 px-2.5 py-1 text-[11px] font-bold text-gray-600 shadow-sm transition hover:bg-pastel-pink/20 disabled:cursor-not-allowed disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200 dark:hover:bg-dream-surface"
              >
                <Trash2 size={12} />
                {t('backup.clear_all_paths')}
              </button>
            )}
            {unmatchedPaths.length > 0 && (
              <span className="rounded-full border border-amber-300/60 bg-amber-50/80 px-2.5 py-1 text-[11px] font-bold text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-200">
                {t('backup.unmatched_badge_label', { count: unmatchedPaths.length })}
              </span>
            )}
            {/* EN: Display count of paths matching visible tree items so clearing checkboxes reliably resets the badge to zero.
                JA: ツリー上に実在・一致する選択数のみをメインバッジへ表示し、全チェック解除時に確実に 0 となるよう統一する。 */}
            <span className="rounded-full bg-pastel-blue/30 px-3 py-1 text-xs font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-200">
              {matchedPaths.length}
            </span>
          </div>
        </div>
        {/* EN: Surface missing files or legacy glob patterns cleanly so users can remove or expand stale rules directly.
            JA: サーバー上に実在しないパスやワイルドカード指定を明示表示し、不要項目の削除または実体フォルダへの展開を行えるようにする。 */}
        {rootsReady && unmatchedPaths.length > 0 && (
          <div className="space-y-2 rounded-2xl border border-amber-200/70 bg-amber-50/70 p-3 shadow-sm dark:border-amber-500/30 dark:bg-amber-500/10">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-1.5 text-xs font-black text-amber-700 dark:text-amber-200">
                <AlertTriangle size={14} className="shrink-0" />
                <span>{t('backup.unmatched_paths_title', { count: unmatchedPaths.length })}</span>
              </div>
              <button
                type="button"
                disabled={disabled}
                onClick={handleRemoveAllUnmatched}
                className="rounded-xl border border-amber-300/70 bg-white/90 px-2.5 py-1 text-[11px] font-bold text-amber-700 shadow-sm transition hover:bg-amber-100/80 disabled:cursor-not-allowed disabled:opacity-50 dark:border-amber-500/30 dark:bg-dream-bg dark:text-amber-200 dark:hover:bg-amber-500/20"
              >
                {t('backup.unmatched_remove_all')}
              </button>
            </div>
            <p className="text-[11px] font-semibold text-amber-700/90 dark:text-amber-200/80">
              {t('backup.unmatched_paths_desc')}
            </p>
            <div className="flex flex-wrap gap-1.5">
              {unmatchedPaths.map((entryPath) => {
                const canExpand = hasGlobMagic(entryPath) && matchRootGlob(entryPath, visibleRoots).length > 0
                return (
                  <span
                    key={entryPath}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-amber-300/60 bg-white/90 px-2.5 py-1 text-xs font-bold text-amber-800 shadow-sm dark:border-amber-500/30 dark:bg-dream-bg/90 dark:text-amber-200"
                  >
                    <span className="font-mono">{entryPath}</span>
                    {canExpand && (
                      <button
                        type="button"
                        disabled={disabled}
                        onClick={() => handleExpandGlob(entryPath)}
                        className="inline-flex items-center gap-0.5 rounded-lg bg-pastel-blue/30 px-1.5 py-0.5 text-[10px] font-black text-gray-700 transition hover:bg-pastel-blue/50 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-dream-surface dark:text-gray-100 dark:hover:bg-dream-border"
                      >
                        <Sparkles size={10} />
                        {t('backup.unmatched_expand_pattern')}
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={disabled}
                      onClick={() => handleRemoveUnmatched(entryPath)}
                      aria-label={t('backup.unmatched_remove_item')}
                      className="rounded-lg p-0.5 text-amber-600 transition hover:bg-amber-100 disabled:cursor-not-allowed disabled:opacity-50 dark:text-amber-300 dark:hover:bg-amber-500/20"
                    >
                      <X size={12} />
                    </button>
                  </span>
                )
              })}
            </div>
          </div>
        )}
        {/* EN: Clarifies behavior when no paths are explicitly selected. JA: 何も選択されていない場合の動作を明示する注記。 */}
        {normalizedSelected.length === 0 && (
          <div className="rounded-2xl border border-amber-200/60 bg-amber-50/60 px-3 py-2 text-[11px] font-bold text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
            {emptyHint}
          </div>
        )}
        <div className="max-h-80 min-h-[8rem] overflow-y-auto rounded-2xl bg-white/70 p-2 dark:bg-dream-bg/70">
          {loading ? (
            <div className="flex h-32 items-center justify-center text-xs text-gray-400">
              {t('common.loading')}
            </div>
          ) : visibleRoots.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-xs text-gray-400">
              {t('backup.tree_empty') || ''}
            </div>
          ) : (
            visibleRoots.map((item) => (
              <PathNode key={item.path} item={item} level={0} mode={mode} serverId={serverId} />
            ))
          )}
        </div>
      </div>
    </TreeCtx.Provider>
  )
}

interface NodeProps {
  item: FileItem
  level: number
  mode: 'include' | 'exclude'
  serverId: string
}

function PathNode({ serverId, item, level, mode }: NodeProps) {
  const ctx = useTreeCtx()
  const [expanded, setExpanded] = useState(false)
  const [children, setChildren] = useState<FileItem[]>([])
  const [loaded, setLoaded] = useState(false)

  const checkboxRef = useRef<HTMLInputElement | null>(null)

  // EN: Fetch direct directory children on expansion and populate loadedMap for parent indeterminate state calculation.
  // JA: サーバー負荷軽減のためディレクトリ展開時に直下要素を遅延取得し、親ノードの半選択状態計算用にキャッシュする。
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

  // EN: Sync native checkbox indeterminate DOM property because HTML attributes cannot express mixed state alone.
  // JA: HTML 属性だけでは表せない半選択状態をネイティブチェックボックスの DOM プロパティへ反映する。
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
        <span
          className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${badgeClass}`}
        >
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
              <PathNode
                key={child.path}
                item={child}
                level={level + 1}
                serverId={serverId}
                mode={mode}
              />
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
