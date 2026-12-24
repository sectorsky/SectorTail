// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: File tree of a backup archive and the selection rules used for partial restores.
 * JA: バックアップの中身を表すツリーと、一部だけを元に戻すときの選択の規則。
 */

export interface ArchiveItem {
  name: string
  size: number
  is_dir: boolean
}

export interface TreeNode {
  name: string
  /** EN: Full path from the archive root. JA: アーカイブの先頭からのパス。 */
  path: string
  is_dir: boolean
  size: number
  children: TreeNode[]
  /** EN: Every file (or empty folder) below this node. JA: この階層より下にある、すべてのファイルと空のフォルダ。 */
  leafPaths: string[]
}

export type NodeState = 'all' | 'partial' | 'none'

function leavesOf(node: TreeNode): string[] {
  if (!node.is_dir) return [node.path]
  if (node.children.length === 0) return node.path ? [node.path] : []
  const leaves: string[] = []
  // EN: A loop instead of push(...list), which overflows the call stack for archives with many files.
  // JA: ファイル数が多いと push(...list) は呼び出しの上限を超えるため、1 件ずつ加える。
  for (const child of node.children) for (const path of child.leafPaths) leaves.push(path)
  return leaves
}

/** EN: Turns the flat archive listing into a nested tree. JA: 平らな一覧を階層のツリーに変換する。 */
export function buildTree(items: ArchiveItem[]): TreeNode {
  const root: TreeNode = { name: '', path: '', is_dir: true, size: 0, children: [], leafPaths: [] }
  const cache = new Map<string, TreeNode>([['', root]])

  for (const item of [...items].sort((a, b) => a.name.localeCompare(b.name))) {
    const segments = item.name.replace(/\\/g, '/').split('/').filter(Boolean)
    let parent = root
    let path = ''
    segments.forEach((segment, index) => {
      path = path ? `${path}/${segment}` : segment
      const isLast = index === segments.length - 1
      let node = cache.get(path)
      if (!node) {
        node = { name: segment, path, is_dir: !isLast || item.is_dir, size: isLast ? item.size : 0, children: [], leafPaths: [] }
        parent.children.push(node)
        cache.set(path, node)
      } else if (isLast) {
        node.is_dir = node.is_dir || item.is_dir
        node.size = item.size
      }
      parent = node
    })
  }

  const finish = (node: TreeNode) => {
    node.children.forEach(finish)
    node.children.sort((a, b) => (a.is_dir === b.is_dir ? a.name.localeCompare(b.name) : a.is_dir ? -1 : 1))
    node.leafPaths = leavesOf(node)
  }
  finish(root)
  return root
}

/** EN: Keeps the matching names and the folders above them. JA: 名前が一致したものと、その上のフォルダだけを残す。 */
export function filterTree(node: TreeNode, query: string): TreeNode | null {
  if (!query) return node
  const needle = query.toLowerCase()
  const visit = (current: TreeNode): TreeNode | null => {
    const children = current.children.map(visit).filter((child): child is TreeNode => child !== null)
    if (children.length === 0 && !current.name.toLowerCase().includes(needle)) return null
    const copy = { ...current, children }
    return { ...copy, leafPaths: leavesOf(copy) }
  }
  return visit(node)
}

export function nodeState(node: TreeNode, selected: Set<string>): NodeState {
  let hits = 0
  for (const path of node.leafPaths) if (selected.has(path)) hits += 1
  if (hits === 0) return 'none'
  return hits === node.leafPaths.length ? 'all' : 'partial'
}

/**
 * EN: Smallest list of paths that covers the selection. Empty means the whole archive.
 * JA: 選択した範囲を表す最小のパス一覧。空の場合は全体を意味する。
 */
export function targetPathsOf(root: TreeNode, selected: Set<string>): string[] {
  if (nodeState(root, selected) !== 'partial') return []
  const paths: string[] = []
  const visit = (node: TreeNode) => {
    const state = nodeState(node, selected)
    if (state === 'all') paths.push(node.path)
    else if (state === 'partial') node.children.forEach(visit)
  }
  root.children.forEach(visit)
  return paths
}

export function folderPathsOf(root: TreeNode): string[] {
  const paths: string[] = []
  const visit = (node: TreeNode) => {
    if (node.is_dir && node.path) paths.push(node.path)
    node.children.forEach(visit)
  }
  visit(root)
  return paths
}
