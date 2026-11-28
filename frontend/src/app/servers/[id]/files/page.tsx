'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Server file manager page (/servers/[id]/files) dynamically loading file tree and file operations UI.
 * JA: ファイルツリーとファイル操作UIをクライアント限定で動的ロードするサーバーファイル管理画面 (/servers/[id]/files)。
 */

import { useParams } from 'next/navigation'
import dynamic from 'next/dynamic'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'

// EN: Load FileManager dynamically on client side without SSR to optimize initial chunk size and prevent hydration mismatch.
// JA: 初期チャンクサイズを削減しハイドレーション不整合を防ぐため、FileManagerをクライアント側限定で動的ロード。
const FileManager = dynamic(
  () => import('@/components/files/FileManager'),
  {
    ssr: false,
    loading: () => <LoadingSpinner className="py-20" />,
  }
)

/**
 * EN: Server file manager page component.
 * JA: サーバーファイル管理ページコンポーネント。
 */
export default function FilesPage() {
  const { t } = useI18n()
  const params = useParams()
  const serverId = params.id as string
  // EN: Generate localized page title and retrieve server name via useServerPageTitle hook.
  // JA: useServerPageTitleフックを使用してローカライズされたタイトルとサーバー名を取得。
  const { title: pageTitle, serverName } = useServerPageTitle(serverId, 'files.title')

  return (
    <AppLayout requiredPermission="server.file.read" title={pageTitle} maxWidth="wide">
      <div className="mx-auto w-full max-w-[1440px] space-y-4">
        <BackButton serverId={serverId} />
        <FileManager serverId={serverId} serverName={serverName} t={t} />
      </div>
    </AppLayout>
  )
}
