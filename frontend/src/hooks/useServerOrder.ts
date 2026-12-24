'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Draft order of the server list. A server group moves as one item, and items the user may not change keep their
 *     place.
 * JA: サーバー一覧の並べ替えの編集中の状態。サーバーグループは 1 つの項目として動かし、変更する権限のない項目は
 *     位置を変えない。
 */

import { useCallback, useMemo, useState } from 'react'
import toast from 'react-hot-toast'
import { serverApi } from '@/lib/api'
import { PERM } from '@/lib/permissions'
import { toServerUnits, type ServerUnit } from '@/lib/serverGroups'
import { extractErrorMessage } from '@/lib/utils'
import { MinecraftServer } from '@/types'

interface UseServerOrderOptions {
  servers: MinecraftServer[]
  hasServerPermission: (permissionKey: string, key: string) => boolean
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
  const [draft, setDraft] = useState<ServerUnit<MinecraftServer>[]>([])
  const [draggedId, setDraggedId] = useState<string | null>(null)
  const [dragOverId, setDragOverId] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const canEdit = useCallback(
    (unit: ServerUnit<MinecraftServer>) => unit.servers.every((server) => hasServerPermission(PERM.SERVER_UPDATE, server.id)),
    [hasServerPermission],
  )
  const units = useMemo(() => toServerUnits(servers), [servers])

  const editableCount = useMemo(
    () => units.filter(canEdit).length,
    [units, canEdit],
  )
  const canReorder = editableCount >= 2

  const displayUnits = isReordering ? draft : units

  const editableIndices = useMemo(
    () =>
      displayUnits.reduce<number[]>((acc, unit, idx) => {
        if (canEdit(unit)) {
          acc.push(idx)
        }
        return acc
      }, []),
    [displayUnits, canEdit],
  )

  const startReorder = useCallback(() => {
    if (!canReorder) return
    setDraft([...units])
    setDraggedId(null)
    setDragOverId(null)
    setIsReordering(true)
  }, [canReorder, units])

  const cancelReorder = useCallback(() => {
    if (saving) return
    setIsReordering(false)
    setDraft([])
    setDraggedId(null)
    setDragOverId(null)
  }, [saving])

  const moveByOffset = useCallback(
    (key: string, delta: -1 | 1) => {
      if (saving) return
      setDraft((prev) => {
        const slots = prev.reduce<number[]>((acc, unit, idx) => {
          if (canEdit(unit)) acc.push(idx)
          return acc
        }, [])
        const editablePos = slots.findIndex((slotIdx) => prev[slotIdx].key === key)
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
    [canEdit, saving],
  )

  const movePrev = useCallback((key: string) => moveByOffset(key, -1), [moveByOffset])
  const moveNext = useCallback((key: string) => moveByOffset(key, 1), [moveByOffset])

  const handleDragStart = useCallback(
    (key: string) => {
      if (saving) return
      setDraggedId(key)
    },
    [saving],
  )

  const handleDragOver = useCallback(
    (targetId: string) => {
      if (saving || !draggedId || draggedId === targetId) {
        return
      }
      setDragOverId(targetId)
    },
    [draggedId, saving],
  )

  const handleDrop = useCallback(
    (targetId: string) => {
      if (saving || !draggedId || draggedId === targetId) {
        setDraggedId(null)
        setDragOverId(null)
        return
      }
      setDraft((prev) => {
        // EN: Permute only editable slots so locked cards stay anchored at their current indices.
        // JA: 編集権限のない固定カードの位置を動かさないよう、編集可能スロット間のみで並びを置換する。
        const slots = prev.reduce<number[]>((acc, unit, idx) => {
          if (canEdit(unit)) acc.push(idx)
          return acc
        }, [])
        const srcPos = slots.findIndex((slotIdx) => prev[slotIdx].key === draggedId)
        const tgtPos = slots.findIndex((slotIdx) => prev[slotIdx].key === targetId)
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
    [canEdit, draggedId, saving],
  )

  const handleDragEnd = useCallback(() => {
    setDraggedId(null)
    setDragOverId(null)
  }, [])

  const saveOrder = useCallback(async () => {
    if (saving || !isReordering) return
    const editableIds = draft.filter(canEdit).flatMap((unit) => unit.servers.map((server) => server.id))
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
      setDraft([])
      setDraggedId(null)
      setDragOverId(null)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('servers.reorder_failed'), t))
    } finally {
      setSaving(false)
    }
  }, [canEdit, cancelReorder, draft, isReordering, onSaved, saving, t])

  const getItemState = useCallback(
    (key: string): ServerOrderItemState => {
      const unit = displayUnits.find((item) => item.key === key)
      if (!unit || !canEdit(unit)) {
        return { canEdit: false, canMovePrev: false, canMoveNext: false }
      }
      const editablePos = editableIndices.findIndex(
        (slotIdx) => displayUnits[slotIdx]?.key === key,
      )
      return {
        canEdit: true,
        canMovePrev: editablePos > 0,
        canMoveNext: editablePos >= 0 && editablePos < editableIndices.length - 1,
      }
    },
    [canEdit, displayUnits, editableIndices],
  )

  return {
    isReordering,
    canReorder,
    displayUnits,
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
