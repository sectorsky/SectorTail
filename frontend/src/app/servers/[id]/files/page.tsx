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
import { useParams } from 'next/navigation'
import dynamic from 'next/dynamic'
import AppLayout from '@/components/layout/AppLayout'
import BackButton from '@/components/BackButton'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useServerPageTitle } from '@/hooks/useServerPageTitle'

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
  // [改修①] サーバー名の取得と「サーバー名 - ページ名」タイトル生成を
  // 共通フック useServerPageTitle に集約 (サーバー名は FileManager にも渡す)。
  const { title: pageTitle, serverName } = useServerPageTitle(serverId, 'files.title')

  return (
    <AppLayout requiredPermission="server.file.read" title={pageTitle}>
      <div className="space-y-4">
        <BackButton serverId={serverId} />
        <FileManager serverId={serverId} serverName={serverName} t={t} />
      </div>
    </AppLayout>
  )
}
