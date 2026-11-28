'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook encapsulating draft server card reordering state, slot-safe permutation, and API persistence.
 * JA: サーバーカード並び替えの編集中状態、権限に応じたスロット維持並び替え、および API 保存を管理するカスタムフック。
 */

import { useCallback, useMemo, useState } from 'react'
import toast from 'react-hot-toast'
import { serverApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { extractErrorMessage } from '@/lib/utils'
import { MinecraftServer } from '@/types'

interface UseServerOrderOptions {
  servers: MinecraftServer[]
  hasServerPermission: (permissionKey: string, serverId: string) => boolean
  onSaved: (nextServers: MinecraftServer[]) => void
  t: (key: string, params?: Record<string, string | number>) => string
}

export interface ServerOrderItemState {
  canEdit: boolean
  canMovePrev: boolean
  canMoveNext: boolean
}

/**
 * EN: Manage interactive drag-and-drop and step-based server card reordering for authorized servers.
 * JA: 編集権限のあるサーバーを対象としたドラッグ＆ドロップおよびボタン操作による並べ替え制御を提供する。
 */
export function useServerOrder({
  servers,
  hasServerPermission,
  onSaved,
  t,
}: UseServerOrderOptions) {
  const [isReordering, setIsReordering] = useState(false)
  const [draftServers, setDraftServers] = useState<MinecraftServer[]>([])
  const [draggedId, setDraggedId] = useState<string | null>(null)
  const [dragOverId, setDragOverId] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const canEditServer = useCallback(
    (serverId: string) => hasServerPermission(PERM.SERVER_UPDATE, serverId),
    [hasServerPermission],
  )

  const editableCount = useMemo(
    () => servers.filter((srv) => canEditServer(srv.id)).length,
    [servers, canEditServer],
  )
  const canReorder = editableCount >= 2

  const displayServers = isReordering ? draftServers : servers

  const editableIndices = useMemo(
    () =>
      displayServers.reduce<number[]>((acc, srv, idx) => {
        if (canEditServer(srv.id)) {
          acc.push(idx)
        }
        return acc
      }, []),
    [displayServers, canEditServer],
  )

  const startReorder = useCallback(() => {
    if (!canReorder) return
    setDraftServers([...servers])
    setDraggedId(null)
    setDragOverId(null)
    setIsReordering(true)
  }, [canReorder, servers])

  const cancelReorder = useCallback(() => {
    if (saving) return
    setIsReordering(false)
    setDraftServers([])
    setDraggedId(null)
    setDragOverId(null)
  }, [saving])

  const moveByOffset = useCallback(
    (serverId: string, delta: -1 | 1) => {
      if (saving) return
      setDraftServers((prev) => {
        const slots = prev.reduce<number[]>((acc, srv, idx) => {
          if (canEditServer(srv.id)) acc.push(idx)
          return acc
        }, [])
        const editablePos = slots.findIndex((slotIdx) => prev[slotIdx].id === serverId)
        const targetPos = editablePos + delta
        if (editablePos < 0 || targetPos < 0 || targetPos >= slots.length) {
          return prev
        }
        const next = [...prev]
        const fromIdx = slots[editablePos]
        const toIdx = slots[targetPos]
        ;[next[fromIdx], next[toIdx]] = [next[toIdx], next[fromIdx]]
        return next
      })
    },
    [canEditServer, saving],
  )

  const movePrev = useCallback((serverId: string) => moveByOffset(serverId, -1), [moveByOffset])
  const moveNext = useCallback((serverId: string) => moveByOffset(serverId, 1), [moveByOffset])

  const handleDragStart = useCallback(
    (serverId: string) => {
      if (saving || !canEditServer(serverId)) return
      setDraggedId(serverId)
    },
    [canEditServer, saving],
  )

  const handleDragOver = useCallback(
    (targetId: string) => {
      if (saving || !draggedId || draggedId === targetId || !canEditServer(targetId)) {
        return
      }
      setDragOverId(targetId)
    },
    [canEditServer, draggedId, saving],
  )

  const handleDrop = useCallback(
    (targetId: string) => {
      if (saving || !draggedId || draggedId === targetId) {
        setDraggedId(null)
        setDragOverId(null)
        return
      }
      setDraftServers((prev) => {
        // EN: Permute only editable slots so locked cards stay anchored at their current indices.
        // JA: 編集権限のない固定カードの位置を動かさないよう、編集可能スロット間のみで並びを置換する。
        const slots = prev.reduce<number[]>((acc, srv, idx) => {
          if (canEditServer(srv.id)) acc.push(idx)
          return acc
        }, [])
        const srcPos = slots.findIndex((slotIdx) => prev[slotIdx].id === draggedId)
        const tgtPos = slots.findIndex((slotIdx) => prev[slotIdx].id === targetId)
        if (srcPos < 0 || tgtPos < 0) return prev
        const editableItems = slots.map((slotIdx) => prev[slotIdx])
        const [moved] = editableItems.splice(srcPos, 1)
        editableItems.splice(tgtPos, 0, moved)
        const next = [...prev]
        slots.forEach((slotIdx, i) => {
          next[slotIdx] = editableItems[i]
        })
        return next
      })
      setDraggedId(null)
      setDragOverId(null)
    },
    [canEditServer, draggedId, saving],
  )

  const handleDragEnd = useCallback(() => {
    setDraggedId(null)
    setDragOverId(null)
  }, [])

  const saveOrder = useCallback(async () => {
    if (saving || !isReordering) return
    const editableIds = draftServers
      .filter((srv) => canEditServer(srv.id))
      .map((srv) => srv.id)
    if (editableIds.length === 0) {
      cancelReorder()
      return
    }
    setSaving(true)
    try {
      const res = await serverApi.reorder(editableIds)
      onSaved(res.data)
      toast.success(t('servers.reorder_saved'))
      setIsReordering(false)
      setDraftServers([])
      setDraggedId(null)
      setDragOverId(null)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('servers.reorder_failed'), t))
    } finally {
      setSaving(false)
    }
  }, [canEditServer, cancelReorder, draftServers, isReordering, onSaved, saving, t])

  const getItemState = useCallback(
    (serverId: string): ServerOrderItemState => {
      if (!canEditServer(serverId)) {
        return { canEdit: false, canMovePrev: false, canMoveNext: false }
      }
      const editablePos = editableIndices.findIndex(
        (slotIdx) => displayServers[slotIdx]?.id === serverId,
      )
      return {
        canEdit: true,
        canMovePrev: editablePos > 0,
        canMoveNext: editablePos >= 0 && editablePos < editableIndices.length - 1,
      }
    },
    [canEditServer, displayServers, editableIndices],
  )

  return {
    isReordering,
    canReorder,
    displayServers,
    saving,
    draggedId,
    dragOverId,
    startReorder,
    cancelReorder,
    saveOrder,
    movePrev,
    moveNext,
    handleDragStart,
    handleDragOver,
    handleDrop,
    handleDragEnd,
    getItemState,
  }
}
