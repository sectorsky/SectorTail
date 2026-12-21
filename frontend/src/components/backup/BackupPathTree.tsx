'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: File tree component for selecting included and excluded backup paths with tri-state selection and presets.
 * JA: 3 状態チェックボックスとワンクリックプリセットを備えたバックアップ対象・除外パス選択ツリー。
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { AlertTriangle, Sparkles, Trash2, X } from 'lucide-react'

import BackupPathPresetBar from '@/components/backup/BackupPathPresetBar'
import { PathNode, TreeCtx, type SelState, type TreeCtxValue } from '@/components/backup/BackupPathTreeNode'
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
import type { FileItem } from '@/types'

interface Props {
  serverId: string
  mode: 'include' | 'exclude'
  selected: string[]
  onChange: (paths: string[]) => void
  disabled?: boolean
}

function isDescendantOf(path: string, anc: string): boolean {
  return Boolean(anc) && path.startsWith(anc + '/')
}

function expandAncestorExcluding(
  selected: string[],
  ancestorPath: string,
  targetPath: string,
  loadedMap: Map<string, FileItem[]>,
): string[] {
  const result = selected.filter((p) => p !== ancestorPath)
  const expand = (dirPath: string) => {
    const children = loadedMap.get(dirPath)
    if (!children || children.length === 0) return
    for (const c of children) {
      if (isHiddenForBackupTree(c) || c.path === targetPath) continue
      if (targetPath.startsWith(c.path + '/')) expand(c.path)
      else result.push(c.path)
    }
  }
  expand(ancestorPath)
  return result
}

export default function BackupPathTree({ serverId, mode, selected: rawSelected, onChange, disabled = false }: Props) {
  const [roots, setRoots] = useState<FileItem[]>([])
  const [loading, setLoading] = useState(true)
  const [rootsReady, setRootsReady] = useState(false)
  const [loadedMap, setLoadedMap] = useState<Map<string, FileItem[]>>(() => new Map())
  const { t } = useI18n()

  useEffect(() => {
    let cancelled = false
    setLoading(true); setRootsReady(false); setLoadedMap(new Map())
    fileApi
      .list(serverId)
      .then((res) => {
        if (cancelled) return
        setRoots(res.data.items || [])
        setRootsReady(true)
      })
      .catch(() => {
        if (cancelled) return
        setRoots([]); setRootsReady(false)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => { cancelled = true }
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
  const { normalized: normalizedSelected, matched: matchedPaths, unmatched: unmatchedPaths } = useMemo(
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
        return normalizedSelected.some((s) => isDescendantOf(s, item.path)) ? 'indeterminate' : 'unchecked'
      }
      let allChecked = true
      let anyChecked = false
      let visibleCount = 0
      for (const c of children) {
        if (isHiddenForBackupTree(c)) continue
        visibleCount += 1
        const s = computeState(c)
        if (s === 'checked') anyChecked = true
        else if (s === 'indeterminate') { anyChecked = true; allChecked = false }
        else allChecked = false
      }
      if (visibleCount === 0) return 'unchecked'
      if (allChecked) return 'checked'
      return anyChecked ? 'indeterminate' : 'unchecked'
    },
    [normalizedSelected, loadedMap],
  )

  const toggleNode = useCallback(
    (item: FileItem) => {
      if (disabled || isHiddenForBackupTree(item)) return
      const state = computeState(item)
      if (state === 'checked') {
        if (normalizedSelected.includes(item.path)) {
          onChange(normalizedSelected.filter((p) => p !== item.path && !isDescendantOf(p, item.path)))
          return
        }
        const ancestor = normalizedSelected.find((p) => isDescendantOf(item.path, p))
        if (ancestor) {
          onChange(expandAncestorExcluding(normalizedSelected, ancestor, item.path, loadedMap))
          return
        }
        onChange(normalizedSelected.filter((p) => p !== item.path && !isDescendantOf(p, item.path)))
      } else {
        const filtered = normalizedSelected.filter((p) => p !== item.path && !isDescendantOf(p, item.path))
        onChange(filtered.some((p) => isDescendantOf(item.path, p)) ? filtered : [...filtered, item.path])
      }
    },
    [disabled, normalizedSelected, loadedMap, computeState, onChange],
  )

  const handleExpandGlob = useCallback(
    (pattern: string) => {
      if (disabled) return
      const expanded = matchRootGlob(pattern, visibleRoots)
      if (expanded.length === 0) return
      const merged = dedupeBackupPaths([...normalizedSelected.filter((p) => p !== pattern), ...expanded])
      onChange(merged.filter((c) => !merged.some((o) => o !== c && isDescendantOf(c, o))))
    },
    [disabled, normalizedSelected, onChange, visibleRoots],
  )

  const ctxValue = useMemo<TreeCtxValue>(
    () => ({ selected: normalizedSelected, disabled, setSelected: onChange, loadedMap, registerLoaded, computeState, toggleNode }),
    [normalizedSelected, disabled, onChange, loadedMap, registerLoaded, computeState, toggleNode],
  )

  const headerText = mode === 'include' ? t('backup.target_hint_include') : t('backup.target_hint_exclude')
  const emptyHint = mode === 'include' ? t('backup.target_empty_full_backup_include') : t('backup.target_empty_full_backup_exclude')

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
                onClick={() => !disabled && onChange([])}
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
            <span className="rounded-full bg-pastel-blue/30 px-3 py-1 text-xs font-bold text-gray-600 dark:bg-dream-bg dark:text-gray-200">
              {matchedPaths.length}
            </span>
          </div>
        </div>

        {mode === 'include' && (
          <BackupPathPresetBar serverId={serverId} visibleRoots={visibleRoots} disabled={disabled} onApply={onChange} />
        )}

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
                onClick={() => !disabled && onChange(normalizedSelected.filter((p) => !unmatchedPaths.includes(p)))}
                className="rounded-xl border border-amber-300/70 bg-white/90 px-2.5 py-1 text-[11px] font-bold text-amber-700 shadow-sm hover:bg-amber-100/80 disabled:opacity-50 dark:border-amber-500/30 dark:bg-dream-bg dark:text-amber-200"
              >
                {t('backup.unmatched_remove_all')}
              </button>
            </div>
            <p className="text-[11px] font-semibold text-amber-700/90 dark:text-amber-200/80">{t('backup.unmatched_paths_desc')}</p>
            <div className="flex flex-wrap gap-1.5">
              {unmatchedPaths.map((entryPath) => {
                const canExpand = hasGlobMagic(entryPath) && matchRootGlob(entryPath, visibleRoots).length > 0
                return (
                  <span key={entryPath} className="inline-flex items-center gap-1.5 rounded-xl border border-amber-300/60 bg-white/90 px-2.5 py-1 text-xs font-bold text-amber-800 shadow-sm dark:border-amber-500/30 dark:bg-dream-bg/90 dark:text-amber-200">
                    <span className="font-mono">{entryPath}</span>
                    {canExpand && (
                      <button type="button" disabled={disabled} onClick={() => handleExpandGlob(entryPath)} className="inline-flex items-center gap-0.5 rounded-lg bg-pastel-blue/30 px-1.5 py-0.5 text-[10px] font-black text-gray-700 disabled:opacity-50 dark:bg-dream-surface dark:text-gray-100">
                        <Sparkles size={10} />
                        {t('backup.unmatched_expand_pattern')}
                      </button>
                    )}
                    <button type="button" disabled={disabled} onClick={() => !disabled && onChange(normalizedSelected.filter((p) => p !== entryPath))} aria-label={t('backup.unmatched_remove_item')} className="rounded-lg p-0.5 text-amber-600 hover:bg-amber-100 disabled:opacity-50 dark:text-amber-300">
                      <X size={12} />
                    </button>
                  </span>
                )
              })}
            </div>
          </div>
        )}

        {normalizedSelected.length === 0 && (
          <div className="rounded-2xl border border-amber-200/60 bg-amber-50/60 px-3 py-2 text-[11px] font-bold text-amber-700 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
            {emptyHint}
          </div>
        )}

        <div className="max-h-80 min-h-[8rem] overflow-y-auto rounded-2xl bg-white/70 p-2 dark:bg-dream-bg/70">
          {loading ? (
            <div className="flex h-32 items-center justify-center text-xs text-gray-400">{t('common.loading')}</div>
          ) : visibleRoots.length === 0 ? (
            <div className="flex h-32 items-center justify-center text-xs text-gray-400">{t('backup.tree_empty') || ''}</div>
          ) : (
            visibleRoots.map((item) => <PathNode key={item.path} item={item} level={0} mode={mode} serverId={serverId} />)
          )}
        </div>
      </div>
    </TreeCtx.Provider>
  )
}
