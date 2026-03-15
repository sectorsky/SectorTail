'use client'
import { useState } from 'react'
import { motion } from 'framer-motion'
import { MinecraftServer } from '@/types'
import { serverApi } from '@/lib/api'
import {
  Play, Square, RotateCcw, Settings, Terminal,
  FolderOpen, Archive, Download, CheckCircle, Trash2, AlertTriangle,
} from 'lucide-react'
import Link from 'next/link'
import toast from 'react-hot-toast'
import { cn, STATUS_COLORS, STATUS_LABELS, SERVER_TYPE_LABELS, SERVER_TYPE_COLORS } from '@/lib/utils'

interface ServerCardProps {
  server: MinecraftServer
  onRefresh: () => void
  onDelete?: () => void   // 機能①: 削除トリガー
}

const SERVER_EMOJI: Record<string, string> = {
  vanilla: '🌿', paper: '📄', spigot: '🔧',
  forge: '⚙️', fabric: '🧵', bedrock: '🪨',
}

export default function ServerCard({ server, onRefresh, onDelete }: ServerCardProps) {
  const isRunning  = server.status === 'running'
  const isGhost    = (server as any).ghost === true || server.status === 'lost'
  const isProcessing = ['starting', 'stopping'].includes(server.status)
  const [downloading, setDownloading]   = useState(false)
  const [acceptingEula, setAcceptingEula] = useState(false)

  const action = async (fn: () => Promise<any>, msg: string) => {
    try {
      await fn()
      toast.success(msg)
      setTimeout(onRefresh, 1000)
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'エラーが発生しました')
    }
  }

  const handleDownloadJar = async () => {
    setDownloading(true)
    try {
      await serverApi.downloadJar(server.id)
      toast.success('ダウンロードを開始しました。完了後に起動できます。')
      setTimeout(onRefresh, 3000)
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'ダウンロードに失敗しました')
    } finally {
      setDownloading(false)
    }
  }

  const handleAcceptEula = async () => {
    setAcceptingEula(true)
    try {
      await serverApi.acceptEula(server.id)
      toast.success('EULAに同意しました！')
      onRefresh()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'エラーが発生しました')
    } finally {
      setAcceptingEula(false)
    }
  }

  const canStart = !isGhost && server.eula_accepted && !isProcessing && (server as any).jar_ready

  // 機能②: ゴーストサーバーは特別なカード表示
  if (isGhost) {
    return (
      <motion.div
        layout
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="card-puffy p-5 flex flex-col gap-4 border-2 border-orange-200 dark:border-orange-800/40 bg-orange-50/50 dark:bg-orange-900/10"
      >
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 bg-orange-100 dark:bg-orange-900/30 rounded-2xl flex items-center justify-center text-2xl">
              👻
            </div>
            <div>
              <h3 className="font-black text-gray-700 dark:text-white text-lg leading-tight">
                {server.display_name || server.name}
              </h3>
              <div className="flex items-center gap-2 mt-1">
                <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-orange-100 text-orange-600">
                  ゴーストサーバー
                </span>
              </div>
            </div>
          </div>
          {onDelete && (
            <button
              onClick={onDelete}
              className="p-2 rounded-xl hover:bg-red-100 dark:hover:bg-red-900/20 text-red-400 transition-colors"
              title="削除"
            >
              <Trash2 size={16} />
            </button>
          )}
        </div>
        <div className="flex items-start gap-2 bg-orange-100 dark:bg-orange-900/20 rounded-xl px-3 py-2.5">
          <AlertTriangle size={15} className="text-orange-500 flex-shrink-0 mt-0.5" />
          <p className="text-xs text-orange-600 dark:text-orange-400 font-semibold">
            サーバーディレクトリが見つかりません。ファイルが外部から削除された可能性があります。
            DBのレコードのみ残っています。
          </p>
        </div>
        {onDelete && (
          <button
            onClick={onDelete}
            className="w-full py-2.5 rounded-2xl border-2 border-red-200 dark:border-red-800 text-red-400 font-bold text-sm hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors flex items-center justify-center gap-2"
          >
            <Trash2 size={14} /> DBから削除する
          </button>
        )}
      </motion.div>
    )
  }

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -2 }}
      className="card-puffy p-5 flex flex-col gap-4"
    >
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 bg-gradient-to-br from-pastel-blue to-pastel-pink rounded-2xl flex items-center justify-center text-2xl shadow-btn">
            {SERVER_EMOJI[server.server_type] || '🌿'}
          </div>
          <div>
            <h3 className="font-black text-gray-800 dark:text-white text-lg leading-tight">
              {server.display_name || server.name}
            </h3>
            <div className="flex items-center gap-2 mt-1">
              <span className={cn('text-xs font-bold px-2 py-0.5 rounded-full', SERVER_TYPE_COLORS[server.server_type])}>
                {SERVER_TYPE_LABELS[server.server_type]}
              </span>
              <span className="text-xs text-gray-400">{server.mc_version}</span>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className={cn('status-dot', server.status)} />
          <span className={cn('text-sm font-bold', STATUS_COLORS[server.status] ?? 'text-gray-400')}>
            {STATUS_LABELS[server.status] ?? server.status}
          </span>
          {/* 機能①: 削除ボタン */}
          {onDelete && (
            <button
              onClick={onDelete}
              className="p-1.5 rounded-xl hover:bg-red-100 dark:hover:bg-red-900/20 text-red-300 hover:text-red-500 transition-colors"
              title="サーバーを削除"
            >
              <Trash2 size={14} />
            </button>
          )}
        </div>
      </div>

      {/* Info row */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { label: 'ポート', value: `:${server.port}` },
          { label: 'メモリ', value: server.max_memory },
          { label: 'Java', value: server.server_type === 'bedrock' ? 'Bedrock' : `JDK${server.java_version}` },
        ].map(({ label, value }) => (
          <div key={label} className="bg-pastel-blue/10 dark:bg-dream-surface rounded-xl px-3 py-2 text-center">
            <p className="text-xs text-gray-400">{label}</p>
            <p className="text-sm font-bold text-gray-700 dark:text-white">{value}</p>
          </div>
        ))}
      </div>

      {/* JAR未ダウンロードバナー */}
      {!(server as any).jar_ready && !isRunning && (
        <div className="flex items-center gap-2 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-700 rounded-xl px-3 py-2">
          <span className="text-yellow-600 text-xs font-bold flex-1">
            📦 実行ファイルが未ダウンロードです
          </span>
          <motion.button
            whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            disabled={downloading}
            onClick={handleDownloadJar}
            className="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-yellow-400 text-white font-bold text-xs shadow-btn disabled:opacity-50"
          >
            <Download size={12} />
            {downloading ? 'DL中...' : 'ダウンロード'}
          </motion.button>
        </div>
      )}

      {/* EULA未同意バナー（Bedrockはスキップ） */}
      {!server.eula_accepted && !isRunning && server.server_type !== 'bedrock' && (
        <div className="flex items-center gap-2 bg-pink-50 dark:bg-pink-900/20 border border-pink-200 dark:border-pink-700 rounded-xl px-3 py-2">
          <span className="text-pink-600 text-xs font-bold flex-1">
            📜 起動前にEULAへの同意が必要です
          </span>
          <motion.button
            whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
            disabled={acceptingEula}
            onClick={handleAcceptEula}
            className="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-pink-400 text-white font-bold text-xs shadow-btn disabled:opacity-50"
          >
            <CheckCircle size={12} />
            {acceptingEula ? '処理中...' : '同意する'}
          </motion.button>
        </div>
      )}

      {/* 操作ボタン */}
      <div className="flex items-center gap-2 flex-wrap">
        {!isRunning ? (
          <motion.button
            whileHover={{ scale: canStart ? 1.05 : 1 }}
            whileTap={{ scale: canStart ? 0.95 : 1 }}
            disabled={!canStart}
            onClick={() => action(() => serverApi.start(server.id), '起動しました！')}
            className="flex-1 flex items-center justify-center gap-2 py-2.5 rounded-2xl bg-green-400 text-white font-bold shadow-btn text-sm disabled:opacity-40 disabled:cursor-not-allowed"
          >
            <Play size={14} fill="currentColor" /> 起動
          </motion.button>
        ) : (
          <>
            <motion.button
              whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
              onClick={() => action(() => serverApi.stop(server.id), '停止しました')}
              className="flex-1 flex items-center justify-center gap-2 py-2.5 rounded-2xl bg-red-400 text-white font-bold shadow-btn text-sm"
            >
              <Square size={14} fill="currentColor" /> 停止
            </motion.button>
            <motion.button
              whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
              onClick={() => action(() => serverApi.restart(server.id), '再起動しました')}
              className="flex-1 flex items-center justify-center gap-2 py-2.5 rounded-2xl bg-yellow-400 text-white font-bold shadow-btn text-sm"
            >
              <RotateCcw size={14} /> 再起動
            </motion.button>
          </>
        )}
      </div>

      {/* 詳細リンク */}
      <div className="grid grid-cols-4 gap-2">
        {[
          { href: `/servers/${server.id}/console`, icon: Terminal,   label: 'コンソール' },
          { href: `/servers/${server.id}/files`,   icon: FolderOpen, label: 'ファイル' },
          { href: `/servers/${server.id}/backup`,  icon: Archive,    label: 'バックアップ' },
          { href: `/servers/${server.id}/settings`,icon: Settings,   label: '設定' },
        ].map(({ href, icon: Icon, label }) => (
          <Link key={href} href={href}>
            <motion.div
              whileHover={{ scale: 1.05 }}
              className="flex flex-col items-center gap-1 p-2 rounded-xl hover:bg-pastel-blue/20 dark:hover:bg-dream-surface transition-colors cursor-pointer"
            >
              <Icon size={16} className="text-gray-500 dark:text-gray-400" />
              <span className="text-xs text-gray-500 dark:text-gray-400 font-semibold">{label}</span>
            </motion.div>
          </Link>
        ))}
      </div>
    </motion.div>
  )
}