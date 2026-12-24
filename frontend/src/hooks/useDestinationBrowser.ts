// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Folder browsing on a backup destination, including destinations that are not saved yet.
 * JA: コピー先のフォルダを一覧するフック。まだ保存していないコピー先にも対応する。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { backupDestApi } from '@/lib/api'
import { canBrowseDestination, isOAuthType, readCredentials, stripMaskedSecrets } from '@/lib/authState'
import { extractErrorMessage } from '@/lib/utils'
import type { BackupStorageTarget, BackupStorageType, BrowseResult, RemoteEntry } from '@/types'

/** EN: Recognizes raw server errors that have a clearer message. JA: 分かりやすい文言に置き換えられる、サーバーのエラーを見分ける。 */
function errorKeyOf(raw: string): string {
  const text = raw.trim().toLowerCase()
  if (!text) return 'backup.destination.browserFetchFail'
  if (text.startsWith('i18n:')) return raw.trim().slice('i18n:'.length).split('?')[0]
  if (text.includes('access_token') || (text.includes('ascii') && text.includes('codec'))) return 'backup.destination.browserAccessTokenMissing'
  if (text.includes('token expired') || text.includes('401')) return 'backup.destination.browserTokenExpired'
  if (text.includes('destination not found')) return 'backup.destination.browserDestinationNotFound'
  return ''
}

function blockedKeyOf(type: BackupStorageType): string {
  if (isOAuthType(type)) return 'backup.destination.browserOauthMissingToken'
  return type === 's3' ? 'backup.destination.browserS3Missing' : 'backup.destination.browserGenericMissing'
}

/** EN: Folder names from the top to the current one. JA: 一番上から今のフォルダまでの名前。 */
export function pathSegments(displayPath: string, path: string): string[] {
  if (displayPath) return displayPath.split(/\s*\/\s*/).filter(Boolean)
  const names = path.split(/[\\/]+/).filter(Boolean)
  return path.startsWith('/') ? ['/', ...names] : names
}

interface Options {
  target: BackupStorageTarget
  serverId: string
  profileId: string | null
}

export function useDestinationBrowser({ target, serverId, profileId }: Options) {
  const { t } = useI18n()
  const type = target.storage_type
  const credentials = useMemo(() => readCredentials(target), [target])
  const initialPath = target.remote_path || target.root_path_or_id || ''
  const blocked = canBrowseDestination(type, credentials, target) ? '' : t(blockedKeyOf(type))

  const [path, setPath] = useState(initialPath)
  const [selected, setSelected] = useState({ path: initialPath, name: '' })
  const [data, setData] = useState<BrowseResult | null>(null)
  const [loading, setLoading] = useState(!blocked)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const historyRef = useRef<string[]>([])

  const request = useCallback(async (folder: string, query: string) => {
    const position = { path: folder || null, search: query || null }
    const browseInput = () => backupDestApi.browse({ type, credentials: stripMaskedSecrets(credentials), remote_path: initialPath, ...position })
    if (!profileId) return browseInput()
    try {
      // EN: The unsaved form is sent along, so edits made since the last save are respected.
      // JA: 最後の保存から変えた内容も反映されるよう、入力中の情報も一緒に送る。
      return await backupDestApi.browseSaved(serverId, profileId, target.id, {
        ...position,
        override_target: { storage_type: type, credentials, remote_path: initialPath, root_path_or_id: initialPath, name: target.name },
      })
    } catch (err: any) {
      const detail = String(err?.response?.data?.detail || err?.message || '').toLowerCase().replaceAll(' ', '')
      if (err?.response?.status !== 404 && !detail.includes('destinationnotfound')) throw err
      return browseInput()
    }
  }, [credentials, initialPath, profileId, serverId, target.id, target.name, type])

  const load = useCallback(async (folder: string, query = '') => {
    setLoading(true)
    setError('')
    try {
      setData((await request(folder, query)).data)
    } catch (err: any) {
      const key = errorKeyOf(String(err?.response?.data?.detail || err?.message || ''))
      setError(key ? t(key) : extractErrorMessage(err, t('backup.destination.browserFetchFail'), t))
      setData({ current: folder, parent: null, entries: [] })
    } finally {
      setLoading(false)
    }
  }, [request, t])

  // EN: Loads once when the dialog opens; later loads follow the user's moves. JA: 開いたときに 1 度だけ読み込み、以降は利用者の移動に合わせて読み込む。
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { if (!blocked) void load(initialPath) }, [])

  const goTo = (folder: string, name: string) => {
    setPath(folder)
    setSelected({ path: folder, name })
    setSearch('')
    void load(folder)
  }
  const enter = (entry: RemoteEntry) => {
    if (!entry.is_dir) return
    historyRef.current.push(path)
    goTo(entry.path, entry.display_path || entry.name || '')
  }
  const parent = data?.parent
  const goUp = () => {
    if (parent !== null && parent !== undefined) {
      historyRef.current.push(path)
      goTo(parent, data?.parent_display_path || '')
      return
    }
    const previous = historyRef.current.pop()
    if (previous !== undefined) goTo(previous, '')
  }

  return {
    blocked, data, loading, error, search, setSearch,
    enter,
    goUp,
    reload: () => void load(path, search),
    chosenPath: selected.path || path,
    chosenName: selected.name || data?.current_display_path || '',
    segments: pathSegments(data?.current_display_path || '', data?.current || path),
  }
}
