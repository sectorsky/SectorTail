// src/components/server/ServerCard.tsx - Enhanced with icons and delete
'use client'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { MinecraftServer } from '@/types'
import { Play, Square, RotateCcw, Trash2, Settings, Terminal } from 'lucide-react'
import { serverApi } from '@/lib/api'
import toast from 'react-hot-toast'
import Image from 'next/image'

interface Props {
  server: MinecraftServer
  onRefresh: () => void
}

const STATUS_LABELS: Record<string, { label: string; color: string }> = {
  running:  { label: '稼働中',   color: 'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400' },
  stopped:  { label: '停止中',   color: 'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400' },
  starting: { label: '起動中',   color: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-400' },
  stopping: { label: '停止処理中', color: 'bg-orange-100 text-orange-600 dark:bg-orange-900/30 dark:text-orange-400' },
  crashed:  { label: 'クラッシュ', color: 'bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400' },
  lost:     { label: 'ロスト',   color: 'bg-purple-100 text-purple-600 dark:bg-purple-900/30 dark:text-purple-400' },
}

const TYPE_ICONS: Record<string, string> = {
  vanilla: '/images/icon-vanilla.svg',
  paper:   '/images/icon-paper.svg',
  spigot:  '/images/icon-paper.svg',
  forge:   '/images/icon-forge.svg',
  fabric:  '/images/icon-fabric.svg',
  bedrock: '/images/icon-bedrock.svg',
}

export default function ServerCard({ server, onRefresh }: Props) {
  const statusInfo = STATUS_LABELS[server.status] || STATUS_LABELS.stopped
  const iconSrc = TYPE_ICONS[server.server_type] || '/images/icon-grass.svg'

  const start = async (e: React.MouseEvent) => {
    e.preventDefault()
    try {
      await serverApi.start(server.id)
      toast.success('起動リクエストを送信しました')
      setTimeout(onRefresh, 1500)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || '起動に失敗しました')
    }
  }

  const stop = async (e: React.MouseEvent) => {
    e.preventDefault()
    try {
      await serverApi.stop(server.id)
      toast.success('停止リクエストを送信しました')
      setTimeout(onRefresh, 1500)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || '停止に失敗しました')
    }
  }

  const restart = async (e: React.MouseEvent) => {
    e.preventDefault()
    if (!confirm('再起動しますか？')) return
    try {
      await serverApi.restart(server.id)
      toast.success('再起動リクエストを送信しました')
      setTimeout(onRefresh, 1500)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || '再起動に失敗しました')
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="card-puffy p-5 hover:shadow-puffy-dark transition-shadow"
    >
      <Link href={`/servers/${server.id}`} className="block">
        <div className="flex items-start gap-4">
          {/* アイコン */}
          <div className="w-14 h-14 rounded-2xl overflow-hidden bg-pastel-blue/20 flex items-center justify-center flex-shrink-0 shadow-btn">
            <img
              src={iconSrc}
              alt={server.server_type}
              width={56}
              height={56}
              className="w-full h-full object-cover"
              onError={(e) => { (e.target as HTMLImageElement).style.display='none' }}
            />
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex items-start justify-between gap-2 flex-wrap">
              <div>
                <h3 className="font-black text-gray-800 dark:text-white text-lg leading-none truncate">
                  {server.display_name || server.name}
                </h3>
                <p className="text-xs text-gray-400 mt-0.5 font-mono">
                  {server.server_type} {server.mc_version && `· ${server.mc_version}`} · :{server.port}
                </p>
              </div>
              <span className={`text-xs font-bold px-3 py-1 rounded-full flex items-center gap-1.5 flex-shrink-0 ${statusInfo.color}`}>
                <span className={`w-1.5 h-1.5 rounded-full ${server.status === 'running' ? 'bg-green-500 animate-pulse' : server.status === 'crashed' ? 'bg-red-500 animate-pulse' : 'bg-current'}`} />
                {statusInfo.label}
              </span>
            </div>

            {/* ステータスバー */}
            {server.status === 'running' && (
              <div className="mt-2 flex items-center gap-3 text-xs text-gray-500">
                <span>📍 ポート {server.port}</span>
                <span>💾 {server.max_memory}</span>
              </div>
            )}

            {/* Ghost / EULA 警告 */}
            {server.status === 'lost' && (
              <p className="mt-1 text-xs text-purple-500 font-semibold">⚠️ ディレクトリが見つかりません</p>
            )}
            {!server.eula_accepted && server.status !== 'lost' && (
              <p className="mt-1 text-xs text-orange-500 font-semibold">⚠️ EULA未同意</p>
            )}
            {!server.jar_ready && server.status === 'stopped' && server.status !== 'lost' && (
              <p className="mt-1 text-xs text-yellow-600 font-semibold">⏳ JAR ダウンロード中...</p>
            )}
          </div>
        </div>
      </Link>

      {/* アクションボタン */}
      <div className="flex items-center gap-2 mt-4 flex-wrap">
        {server.status === 'stopped' || server.status === 'crashed' ? (
          <button
            onClick={start}
            disabled={!server.jar_ready || !server.eula_accepted || server.status === 'lost'}
            className="flex items-center gap-1.5 px-4 py-2 btn-puffy btn-puffy-green text-gray-700 font-bold text-sm rounded-2xl disabled:opacity-50"
          >
            <Play size={14} /> 起動
          </button>
        ) : server.status === 'running' ? (
          <>
            <button
              onClick={stop}
              className="flex items-center gap-1.5 px-4 py-2 btn-puffy btn-puffy-pink text-gray-700 font-bold text-sm rounded-2xl"
            >
              <Square size={14} /> 停止
            </button>
            <button
              onClick={restart}
              className="flex items-center gap-1.5 px-4 py-2 btn-puffy text-gray-700 font-bold text-sm rounded-2xl"
            >
              <RotateCcw size={14} /> 再起動
            </button>
          </>
        ) : (
          <span className="text-xs text-gray-400 font-semibold px-2 animate-pulse">処理中...</span>
        )}

        <div className="ml-auto flex gap-1">
          <Link
            href={`/servers/${server.id}/console`}
            className="p-2 rounded-xl hover:bg-pastel-blue/20 transition-colors"
            title="コンソール"
          >
            <Terminal size={16} className="text-gray-500" />
          </Link>
          <Link
            href={`/servers/${server.id}/settings`}
            className="p-2 rounded-xl hover:bg-pastel-blue/20 transition-colors"
            title="設定"
          >
            <Settings size={16} className="text-gray-500" />
          </Link>
        </div>
      </div>
    </motion.div>
  )
}
