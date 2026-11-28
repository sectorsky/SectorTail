'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing dynamic document titles and breadcrumbs for server management pages.
 * JA: サーバー管理ページ群の動的ドキュメントタイトルおよびパンくずリストを管理するカスタムフック。
 */

import { useEffect, useState } from 'react'
import { serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { appInfo } from '@/lib/appInfo'

export function useServerPageTitle(serverId: string, pageTitleKey: string) {
  const { t } = useI18n()
  const [serverName, setServerName] = useState('')

  useEffect(() => {
    if (!serverId) return
    let cancelled = false
    serverApi.get(serverId)
      .then((res) => {
        if (cancelled) return
        setServerName(res.data?.display_name || res.data?.name || '')
      })
      .catch(() => {
        // EN: Display only the page title when server details cannot be loaded.
        // JA: サーバー名取得失敗時はページ名のみを表示する。
      })
    return () => { cancelled = true }
  }, [serverId])

  const title = serverName
    ? t('common.server_page_title', { server: serverName, page: t(pageTitleKey) })
    : t(pageTitleKey)

  // EN: Synchronize `document.title` with the selected language and restore on unmount.
  // JA: `document.title` を選択言語に同期する (PWA タスクスイッチャー・ブラウザタブ表示用)。
  useEffect(() => {
    if (!title) return
    const pattern = t('pwa.page_title')
    document.title =
      pattern !== 'pwa.page_title'
        ? pattern.replace('{page}', title)
        : `${title} | ${appInfo.name}`
    return () => {
      document.title = t('pwa.document_title')
    }
  }, [title, t])

  return { title, serverName }
}
