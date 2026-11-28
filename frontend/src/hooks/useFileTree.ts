// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing directory tree hierarchy, expanded folder states, and node traversal.
 * JA: ディレクトリツリー階層構造、展開状態、およびノード走査を管理するカスタムフック。
 */

import { useState, useCallback } from 'react'
import { fileApi } from '@/lib/api'
import { logger } from '@/lib/logger'
import { FileItem } from '@/types'

export interface TreeNode extends FileItem {
  children?: TreeNode[]
  isOpen?: boolean
}

export function useFileTree(serverId: string) {
  const [tree, setTree] = useState<TreeNode[]>([])
  const [loading, setLoading] = useState(false)

  const loadRoot = useCallback(async () => {
    setLoading(true)
    try {
      const res = await fileApi.list(serverId, '')
      setTree(res.data.items.map((i: FileItem) => ({ ...i, isOpen: false })))
    } catch (e) {
      logger.error('Failed to load root tree', e)
    } finally {
      setLoading(false)
    }
  }, [serverId])

  const toggleNode = useCallback(async (nodePath: string) => {
    const updateTree = (nodes: TreeNode[], path: string, children?: TreeNode[]): TreeNode[] => {
      return nodes.map(node => {
        if (node.path === path) {
          return { ...node, isOpen: !node.isOpen, children: children || node.children }
        }
        if (node.children) {
          return { ...node, children: updateTree(node.children, path, children) }
        }
        return node
      })
    }

    // 既に開いている場合は閉じるだけ
    let targetNode: TreeNode | null = null
    const findNode = (nodes: TreeNode[]) => {
      for (const n of nodes) {
        if (n.path === nodePath) targetNode = n
        if (n.children) findNode(n.children)
      }
    }
    findNode(tree)

    if (targetNode && (targetNode as TreeNode).isOpen) {
      setTree(prev => updateTree(prev, nodePath))
      return
    }

    // 閉じている場合は子要素を取得して開く
    try {
      const res = await fileApi.list(serverId, nodePath)
      const children = res.data.items.map((i: FileItem) => ({ ...i, isOpen: false }))
      setTree(prev => updateTree(prev, nodePath, children))
    } catch (e) {
      logger.error('Failed to load children', e)
    }
  }, [serverId, tree])

  return { tree, loading, loadRoot, toggleNode }
}
