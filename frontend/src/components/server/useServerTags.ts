'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing server tag operations with optimistic updates and error rollback.
 * JA: 楽観的 UI 更新とエラー時ロールバックを備えたサーバータグ操作管理カスタムフック。
 */

import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { serverTagApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'
import type { ServerTag } from '@/types'

export interface UseServerTagsResult {
  tags: ServerTag[]
  loading: boolean
  /**
   * EN: Creates a new tag for the target server.
   * JA: 対象サーバーに対して新しいタグを作成する。
   */
  create: (name: string) => Promise<boolean>
  /**
   * EN: Updates the display name of an existing tag.
   * JA: 既存のタグ名を変更・更新する。
   */
  update: (tagId: string, name: string) => Promise<boolean>
  /**
   * EN: Deletes a tag from the target server.
   * JA: 対象サーバーからタグを削除する。
   */
  remove: (tagId: string) => Promise<boolean>
  reload: () => Promise<void>
}

/**
 * EN: Regular expression validating server tag characters against backend constraints.
 * JA: バックエンド制約と整合したタグ名文字列を検証する正規表現。
 */
const TAG_NAME_RE = /^[\w\u3040-\u30ff\u4e00-\u9fff\-\.]+$/u

function normalize(raw: string): string {
  return (raw || '').trim().slice(0, 64)
}

export function useServerTags(serverId: string): UseServerTagsResult {
  const { t } = useI18n()
  const [tags, setTags] = useState<ServerTag[]>([])
  const [loading, setLoading] = useState(true)

  const reload = useCallback(async () => {
    if (!serverId) return
    setLoading(true)
    try {
      const res = await serverTagApi.listForServer(serverId)
      setTags(Array.isArray(res.data) ? (res.data as ServerTag[]) : [])
    } catch {
      // 一覧取得自体の失敗は静かに空に倒す (タグ未対応バックエンドへの互換)
      setTags([])
    } finally {
      setLoading(false)
    }
  }, [serverId])

  useEffect(() => {
    void reload()
  }, [reload])

  const validate = useCallback(
    (name: string): string | null => {
      const n = normalize(name)
      if (!n) return t('server_tags.error_empty')
      if (!TAG_NAME_RE.test(n)) return t('server_tags.error_invalid_chars')
      return null
    },
    [t],
  )

  const create = useCallback(
    async (name: string): Promise<boolean> => {
      const n = normalize(name)
      const err = validate(n)
      if (err) {
        toast.error(err)
        return false
      }
      if (tags.some((tg) => tg.name === n)) {
        toast.error(t('server_tags.error_duplicate'))
        return false
      }
      try {
        const res = await serverTagApi.create(serverId, n)
        setTags((cur) => [...cur, res.data as ServerTag])
        toast.success(t('server_tags.toast_created'))
        return true
      } catch (e: any) {
        toast.error(extractErrorMessage(e, t('server_tags.error_save_failed'), t))
        return false
      }
    },
    [serverId, tags, t, validate],
  )

  const update = useCallback(
    async (tagId: string, name: string): Promise<boolean> => {
      const n = normalize(name)
      const err = validate(n)
      if (err) {
        toast.error(err)
        return false
      }
      if (tags.some((tg) => tg.name === n && tg.id !== tagId)) {
        toast.error(t('server_tags.error_duplicate'))
        return false
      }
      const prev = tags
      setTags((cur) => cur.map((tg) => (tg.id === tagId ? { ...tg, name: n } : tg)))
      try {
        const res = await serverTagApi.update(serverId, tagId, n)
        setTags((cur) => cur.map((tg) => (tg.id === tagId ? (res.data as ServerTag) : tg)))
        toast.success(t('server_tags.toast_updated'))
        return true
      } catch (e: any) {
        setTags(prev)
        toast.error(extractErrorMessage(e, t('server_tags.error_save_failed'), t))
        return false
      }
    },
    [serverId, tags, t, validate],
  )

  const remove = useCallback(
    async (tagId: string): Promise<boolean> => {
      const prev = tags
      setTags((cur) => cur.filter((tg) => tg.id !== tagId))
      try {
        await serverTagApi.remove(serverId, tagId)
        toast.success(t('server_tags.toast_deleted'))
        return true
      } catch (e: any) {
        setTags(prev)
        toast.error(extractErrorMessage(e, t('server_tags.error_delete_failed'), t))
        return false
      }
    },
    [serverId, tags, t],
  )

  return { tags, loading, create, update, remove, reload }
}
