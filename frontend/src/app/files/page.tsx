'use client'
/**
 * グローバルファイル管理ページ（サイドバー「ファイル管理」）
 *
 * [タスク①] 共通化
 * 旧実装では独自の FileManagerPanel を持ち、右クリックメニュー・アクションバー等の
 * 拡張機能が実装されていなかった。
 * servers/[id]/files/page.tsx と同様に共通の FileManager コンポーネントを使用し、
 * 全ての拡張機能（右クリックメニュー、複数選択、アクションバー、ドラッグ＆ドロップ等）を
 * サイドバーからのアクセスでも利用可能にする。
 */
import { useEffect, useState } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { Suspense } from 'react'
import dynamic from 'next/dynamic'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { serverApi } from '@/lib/api'
import { motion } from 'framer-motion'
import { Server, FolderOpen, ArrowLeft } from 'lucide-react'
// [改修①-アイコン] サーバー選択カードのアイコンを ServerIcon に統一。
// (一覧/詳細画面と同じく、server-icon.png 優先 + エディション別 SVG フォールバック)
import ServerIcon from '@/components/server/ServerIcon'
import { useI18n } from '@/contexts/I18nContext'

/**
 * 共通 FileManager を next/dynamic で遅延読み込み。
 * ChunkLoadError 対策と SSR ハイドレーション不整合を防止する。
 */
const FileManager = dynamic(
  () => import('@/components/files/FileManager'),
  {
    ssr: false,
    loading: () => <LoadingSpinner className="py-20" />,
  }
)

function FilesPageInner() {
  const { t } = useI18n()
  const router       = useRouter()
  const searchParams = useSearchParams()
  const [servers,     setServers]     = useState<any[]>([])
  const [loading,     setLoading]     = useState(true)
  const [selectedId,   setSelectedId]   = useState<string | null>(searchParams.get('server'))
  const [selectedName, setSelectedName] = useState('')

  useEffect(() => {
    serverApi.list().then(res => {
      setServers(res.data)
      if (selectedId) {
        const s = res.data.find((x: any) => x.id === selectedId)
        if (s) setSelectedName(s.display_name || s.name)
      }
    }).catch(() => {}).finally(() => setLoading(false))
  }, [selectedId])

  const selectServer = (id: string, name: string) => {
    setSelectedId(id)
    setSelectedName(name)
    router.replace(`/files?server=${id}`, { scroll: false })
  }

  return (
    <AppLayout requiredPermission="menu.files.read" title={t('files.title')}>
      {selectedId ? (
        <div className="space-y-4">
          {/* サーバー選択に戻るボタン + 現在のサーバー名 */}
          <div className="flex items-center gap-3 flex-wrap">
            <motion.button
              whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }}
              onClick={() => {
                setSelectedId(null)
                router.replace('/files', { scroll: false })
              }}
              className="flex items-center gap-1.5 px-3 py-2 rounded-2xl border-2 border-pastel-blue/40 text-gray-500 font-bold text-sm hover:bg-pastel-blue/10 transition-colors"
            >
              <ArrowLeft size={14} />
              {t('files.back_to_select')}
            </motion.button>
            <span className="text-sm font-black text-gray-700 dark:text-white flex items-center gap-2">
              <Server size={16} className="text-blue-400" />
              {selectedName}
            </span>
          </div>

          {/* 共通 FileManager（拡張機能すべて利用可能） */}
          <FileManager serverId={selectedId} serverName={selectedName} t={t} />
        </div>
      ) : (
        /* サーバー選択画面 */
        <div className="space-y-4">
          <p className="text-sm text-gray-500 font-semibold">{t('files.select_server')}</p>
          {loading ? (
            <LoadingSpinner className="py-20" />
          ) : servers.length === 0 ? (
            <div className="card-puffy p-16 text-center">
              <p className="text-gray-400">{t('files.no_servers')}</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {servers.map(s => (
                <motion.button
                  key={s.id}
                  whileHover={{ y: -3, scale: 1.02 }}
                  whileTap={{ scale: 0.97 }}
                  onClick={() => selectServer(s.id, s.display_name || s.name)}
                  className="card-puffy p-5 text-left flex items-center gap-4 w-full"
                >
                  {/* [改修①-アイコン] 絵文字表記を廃止し ServerIcon に統一。
                      サーバー一覧画面と同じアイコンが表示される。 */}
                  <ServerIcon server={s} size={48} className="rounded-2xl" />
                  <div className="min-w-0 flex-1">
                    <p className="font-black text-gray-800 dark:text-white truncate">{s.display_name || s.name}</p>
                    <p className="text-xs text-gray-400 mt-0.5">{s.mc_version} · :{s.port}</p>
                  </div>
                  <FolderOpen size={18} className="text-gray-300 flex-shrink-0" />
                </motion.button>
              ))}
            </div>
          )}
        </div>
      )}
    </AppLayout>
  )
}

export default function FilesPage() {
  return (
    <Suspense fallback={<LoadingSpinner className="py-20" />}>
      <FilesPageInner />
    </Suspense>
  )
}
