'use client';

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
        // 取得失敗時はページ名のみ表示 (従来動作と同等)
      })
    return () => { cancelled = true }
  }, [serverId])

  const title = serverName
    ? t('common.server_page_title', { server: serverName, page: t(pageTitleKey) })
    : t(pageTitleKey)

  // [今回追加] document.title を選択言語のタイトルに同期する。
  // PWA 実行時のタスクスイッチャー / ブラウザタブに反映される。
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
