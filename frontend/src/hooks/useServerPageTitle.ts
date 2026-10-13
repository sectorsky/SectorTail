'use client'
/**
 * useServerPageTitle
 *
 * [改修①] サーバー単位の各ページ (コンソール / ファイル管理 / バックアップ /
 * スケジューラ / プレイヤー / 設定) で、「どのサーバーのページか」を
 * ページタイトル部に表示するための共通フック。
 *
 * - サーバー情報 (display_name 優先、なければ name) を取得し、
 *   i18n キー `common.server_page_title` ("{server} - {page}") に従って
 *   「サーバー名 - ページ名」形式のタイトルを組み立てる。
 * - サーバー情報の取得に失敗した場合 / 取得完了前は、従来通り
 *   ページ名のみを返す (表示崩れや空のハイフンを防ぐフェイルセーフ)。
 * - 表示文言・並び順は言語ファイル (ja_JP / en_US) 側で制御できるため、
 *   ハードコーディングを排除した完全 i18n 対応となっている。
 *
 * [今回追加: PWA / ブラウザタブのタイトル i18n 対応]
 * - 組み立てたタイトルを `document.title` にも反映する。
 *   PWA (standalone) のタスクスイッチャーやブラウザタブのタイトルが
 *   選択言語 (ja/en) に追従するようにするため。
 * - i18n キー `pwa.page_title` ("{page} | Sector-Tail") で整形し、
 *   アンマウント時は `pwa.document_title` (既定タイトル) に戻す。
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
