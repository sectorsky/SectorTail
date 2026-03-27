'use client'
/**
 * サーバーファイル管理ページ
 *
 * [Fix①: ChunkLoadError 対策]
 * FileManager は framer-motion / lucide-react / 複数のカスタムフックを同期 import しており、
 * ルートレイアウト (layout.js) チャンクのサイズを増大させ、
 * ローカルネットワーク（低速回線 / スマートフォン）での読み込みタイムアウトを引き起こしていた。
 *
 * next/dynamic を使って FileManager を Client-side のみで遅延読み込みに変更することで
 * ルートチャンクを軽量化し、ChunkLoadError を解消する。
 * ssr: false によりサーバー側レンダリングをスキップし、
 * ハイドレーション不整合（タッチ判定 / window 参照等）も防止する。
 */
import { useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import dynamic from 'next/dynamic'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import LoadingSpinner from '@/components/LoadingSpinner'
import { serverApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'

// FileManager とその依存ツリー（framer-motion, lucide-react, hooks）を
// サーバーチャンクから切り離し、クライアントで非同期ロードする
const FileManager = dynamic(
  () => import('@/components/files/FileManager'),
  {
    ssr: false,
    loading: () => <LoadingSpinner className="py-20" />,
  }
)

export default function FilesPage() {
  const { t } = useI18n()
  const params = useParams()
  const serverId = params.id as string
  const [serverName, setServerName] = useState('')

  useEffect(() => {
    serverApi.get(serverId)
      .then(res => setServerName(res.data.display_name || res.data.name))
      .catch(() => {})
  }, [serverId])

  return (
    <AppLayout title={t('files.title')}>
      <div className="space-y-4">
        <BackButton serverId={serverId} />
        <FileManager serverId={serverId} serverName={serverName} t={t} />
      </div>
    </AppLayout>
  )
}
