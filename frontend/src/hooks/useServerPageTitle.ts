'use client';
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Custom hook managing dynamic document titles and breadcrumbs for server management pages.
 * JA: サーバー管理ページ群の動的ドキュメントタイトルおよびパンくずリストを管理するカスタムフック。
 */

import { useEffect } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { useServerSummary } from '@/hooks/useServerSummary'
import { appInfo } from '@/lib/appInfo'

export function useServerPageTitle(serverId: string, pageTitleKey: string) {
  const { t } = useI18n()
  const server = useServerSummary(serverId)
  const serverName = server?.display_name || server?.name || ''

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
