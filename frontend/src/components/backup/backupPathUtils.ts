// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Pure path normalization, glob matching, and tree reconciliation helpers for BackupPathTree.
 * JA: バックアップ対象パス選択ツリー（BackupPathTree）向けのパス正規化・グロブ照合・一致分類ヘルパー群。
 */
import { FileItem } from '@/types'

/**
 * EN: File names always omitted from backup path selection UI and counts.
 * JA: バックアップ対象選択 UI および件数集計から常に除外するシステムファイル名集合。
 */
export const HIDDEN_BACKUP_TREE_FILE_NAMES = new Set<string>(['session.lock'])

/**
 * EN: Structured result separating normalized selected paths into tree-matched and unmatched entries.
 * JA: 正規化済み選択パスをツリー一致済みと未検出・パターン指定へ分類した判定結果。
 */
export interface ClassifiedBackupPaths {
  normalized: string[]
  matched: string[]
  unmatched: string[]
}

/**
 * EN: Determine whether a file item is hidden from backup selection trees.
 * JA: ファイル項目をバックアップツリー表示および集計対象から除外するかを判定する。
 */
export function isHiddenForBackupTree(item: FileItem): boolean {
  return !item.is_dir && HIDDEN_BACKUP_TREE_FILE_NAMES.has(item.name)
}

/**
 * EN: Filter out system-reserved hidden entries from a file listing array.
 * JA: 一覧配列から常に除外対象のシステムファイルを除いた表示用アイテム一覧を返す。
 */
export function visibleBackupTreeItems(items: FileItem[]): FileItem[] {
  return items.filter((item) => !isHiddenForBackupTree(item))
}

/**
 * EN: Normalize a relative backup path into slash-delimited canonical form without leading or trailing slashes.
 * JA: バックアップ相対パスをスラッシュ区切りの先頭・末尾スラッシュなし正規形式へ変換する。
 */
export function normalizeBackupPath(raw: string): string {
  let norm = String(raw || '').replace(/\\/g, '/').trim()
  while (norm.startsWith('./')) {
    norm = norm.slice(2)
  }
  norm = norm.replace(/^\/+|\/+$/g, '')
  return norm === '.' ? '' : norm
}

/**
 * EN: Deduplicate and sanitize selected backup paths, dropping blanks and always-skipped basenames.
 * JA: 選択済みバックアップパスを正規化・重複排除し、空文字および常時除外ファイルを取り除く。
 */
export function dedupeBackupPaths(paths: string[]): string[] {
  const seen = new Set<string>()
  const result: string[] = []
  for (const raw of paths) {
    const norm = normalizeBackupPath(raw)
    if (!norm) continue
    const base = norm.includes('/') ? norm.slice(norm.lastIndexOf('/') + 1) : norm
    if (HIDDEN_BACKUP_TREE_FILE_NAMES.has(base)) continue
    if (seen.has(norm)) continue
    seen.add(norm)
    result.push(norm)
  }
  return result
}

/**
 * EN: Check whether a path string contains shell wildcard metacharacters (*, ?, [...]).
 * JA: パス文字列にワイルドカード記号 (*, ?, [...]) が含まれているかを判定する。
 */
export function hasGlobMagic(path: string): boolean {
  return /[*?[\]]/.test(path)
}

/**
 * EN: Expand a top-level glob pattern against loaded visible root items without crossing directories.
 * JA: ルート直下の表示項目に対してトップレベル限定のグロブパターンを展開し一致パスを返す。
 */
export function matchRootGlob(pattern: string, visibleRoots: FileItem[]): string[] {
  const norm = normalizeBackupPath(pattern)
  if (!norm || norm.includes('/')) return []
  const escaped = norm
    .replace(/[.+^${}()|[\]\\*?]/g, '\\$&')
    .replace(/\\\*/g, '[^/]*')
    .replace(/\\\?/g, '[^/]')
  const regex = new RegExp(`^${escaped}$`)
  const matched: string[] = []
  for (const item of visibleRoots) {
    if (isHiddenForBackupTree(item)) continue
    if (item.name === 'backups') continue
    if (regex.test(item.name)) {
      const pathNorm = normalizeBackupPath(item.path)
      if (pathNorm) matched.push(pathNorm)
    }
  }
  return dedupeBackupPaths(matched)
}

/**
 * EN: Classify selected backup paths into tree-matched entries and missing or wildcard entries.
 * JA: 選択済みパスを現在のツリー上に一致する項目と未検出・ワイルドカード項目へ分類する。
 */
export function classifySelectedPaths(
  selected: string[],
  visibleRoots: FileItem[],
  loadedMap: Map<string, FileItem[]>,
  rootsReady: boolean,
): ClassifiedBackupPaths {
  const normalized = dedupeBackupPaths(selected)
  if (!rootsReady) {
    return {
      normalized,
      matched: normalized,
      unmatched: [],
    }
  }

  const matched: string[] = []
  const unmatched: string[] = []

  for (const entryPath of normalized) {
    if (hasGlobMagic(entryPath)) {
      unmatched.push(entryPath)
      continue
    }
    const segments = entryPath.split('/').filter(Boolean)
    if (segments.length === 0) continue

    const rootItem = visibleRoots.find(
      (it) => normalizeBackupPath(it.path) === segments[0] || it.name === segments[0],
    )
    if (!rootItem) {
      unmatched.push(entryPath)
      continue
    }
    if (segments.length === 1) {
      matched.push(entryPath)
      continue
    }
    if (!rootItem.is_dir) {
      unmatched.push(entryPath)
      continue
    }

    let missing = false
    for (let i = 1; i < segments.length; i += 1) {
      const parentPath = segments.slice(0, i).join('/')
      if (!loadedMap.has(parentPath)) {
        // EN: Unexpanded parent directories remain matched until loaded and inspected.
        // JA: 未展開の親ディレクトリ配下は誤って未検出扱いしないよう一致済みとして保持する。
        break
      }
      const children = visibleBackupTreeItems(loadedMap.get(parentPath) || [])
      const targetPrefix = segments.slice(0, i + 1).join('/')
      const child = children.find(
        (c) => normalizeBackupPath(c.path) === targetPrefix || c.name === segments[i],
      )
      if (!child || (i < segments.length - 1 && !child.is_dir)) {
        missing = true
        break
      }
    }

    if (missing) {
      unmatched.push(entryPath)
    } else {
      matched.push(entryPath)
    }
  }

  return { normalized, matched, unmatched }
}
