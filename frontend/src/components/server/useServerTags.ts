/**
 * サーバー設定画面の「タグ管理」セクションで使うカスタムフック。
 *
 * 責務:
 *  - 指定サーバーの手動タグ一覧を取得する
 *  - 新規追加 / 名称変更 / 削除 を呼び出す
 *  - 楽観 UI 更新 + 失敗時のロールバック
 *
 * ServerTagManager.tsx (UI) から呼ばれる。
 * ファイル分割の方針 (1ファイル最大300行) に従い、UI とロジックを分離している。
 */
'use client'
import { useCallback, useEffect, useState } from 'react'
import toast from 'react-hot-toast'

import { useI18n } from '@/contexts/I18nContext'
import { serverTagApi } from '@/lib/api'
import type { ServerTag } from '@/types'

export interface UseServerTagsResult {
  tags: ServerTag[]
  loading: boolean
  /** タグの新規追加 (重複・空文字は API 側でも弾くがクライアントでも一次チェック)。 */
  create: (name: string) => Promise<boolean>
  /** タグ名の変更。 */
  update: (tagId: string, name: string) => Promise<boolean>
  /** タグの削除。 */
  remove: (tagId: string) => Promise<boolean>
  reload: () => Promise<void>
}

/** クライアント側で簡易チェックする正規表現 (バックエンドと同じ文字種)。 */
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
        const msg = e?.response?.data?.detail || t('server_tags.error_save_failed')
        toast.error(String(msg))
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
        const msg = e?.response?.data?.detail || t('server_tags.error_save_failed')
        toast.error(String(msg))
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
        const msg = e?.response?.data?.detail || t('server_tags.error_delete_failed')
        toast.error(String(msg))
        return false
      }
    },
    [serverId, tags, t],
  )

  return { tags, loading, create, update, remove, reload }
}
