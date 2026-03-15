'use client'
import { useState } from 'react'
import { motion } from 'framer-motion'
import { MinecraftServer } from '@/types'
import { serverApi } from '@/lib/api'
import {
  Play, Square, RotateCcw, Zap, Settings, Terminal,
  FolderOpen, Archive, Users, Globe, Download, CheckCircle
} from 'lucide-react'
import Link from 'next/link'
import toast from 'react-hot-toast'
import { cn, STATUS_COLORS, STATUS_LABELS, SERVER_TYPE_LABELS, SERVER_TYPE_COLORS, formatUptime } from '@/lib/utils'

interface ServerCardProps {
  server: MinecraftServer
  onRefresh: () => void
}

const SERVER_EMOJI: Record<string, string> = {
  vanilla: '🌿', paper: '📄', spigot: '🔧',
  forge: '⚙️', fabric: '🧵', bedrock: '🪨',
}

export default function ServerCard({ server, onRefresh }: ServerCardProps) {
  const isRunning = server.status === 'running'
  // Bug Fix ①: starting/stopping中だけprocessingとし、stopped/crashed は起動可能とする
  const isProcessing = ['starting', 'stopping'].includes(server.status)
  const [downloading, setDownloading] = useState(false)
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

  // Bug Fix ②: JARダウンロード処理
  const handleDownloadJar = async () => {
    setDownloading(true)
    try {
      await serverApi.downloadJar(server.id)
      toast.success('サーバーJARのダウンロードを開始しました。完了後に起動できます。')
      setTimeout(onRefresh, 3000)
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'ダウンロードに失敗しました')
    } finally {
      setDownloading(false)
    }
  }

  // Bug Fix ①: EULA同意処理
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

  // Bug Fix ①: 起動可能かどうかの判定
  // eula_acceptedがtrueで、処理中でなければ起動ボタンを有効にする
  const canStart = server.eula_accepted && !isProcessing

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
          <span className={cn('text-sm font-bold', STATUS_COLORS[server.status])}>
            {STATUS_LABELS[server.status]}
          </span>
        </div>
      </div>

      {/* Info row */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { label: 'ポート', value: `:${server.port}` },
          { label: 'メモリ', value: server.max_memory },
          { label: 'Java', value: `JDK${server.java_version}` },
        ].map(({ label, value }) => (
          <div key={label} className="bg-pastel-blue/10 dark:bg-dream-surface rounded-xl px-3 py-2 text-center">
            <p className="text-xs text-gray-400">{label}</p>
            <p className="text-sm font-bold text-gray-700 dark:text-white">{value}</p>
          </div>
        ))}
      </div>

      {/* Bug Fix ②: JARファイルが未ダウンロードの場合の案内バナー */}
      {!server.jar_ready && !isRunning && (
        <div className="flex items-center gap-2 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-700 rounded-xl px-3 py-2">
          <span className="text-yellow-600 text-xs font-bold flex-1">
            📦 サーバーJARが未ダウンロードです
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

      {/* Bug Fix ①: EULAが未同意の場合の案内バナー */}
      {!server.eula_accepted && !isRunning && (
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

      {/* Actions */}
      <div className="flex items-center gap-2 flex-wrap">
        {!isRunning ? (
          <motion.button
            whileHover={{ scale: canStart ? 1.05 : 1 }}
            whileTap={{ scale: canStart ? 0.95 : 1 }}
            // Bug Fix ①: eula_accepted=true かつ 処理中でない場合のみ有効化
            disabled={!canStart}
            onClick={() => action(() => serverApi.start(server.id), '起動しました！')}
            className="flex-1 flex items-center justify-center gap-2 py-2.5 rounded-2xl bg-green-400 text-white font-bold shadow-btn text-sm disabled:opacity-40 disabled:cursor-not-allowed"
            title={
              !server.eula_accepted
                ? 'EULAへの同意が必要です'
                : isProcessing
                ? '処理中です'
                : ''
            }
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

      {/* Detail links */}
      <div className="grid grid-cols-4 gap-2">
        {[
          { href: `/servers/${server.id}/console`, icon: Terminal, label: 'コンソール' },
          { href: `/servers/${server.id}/files`,   icon: FolderOpen, label: 'ファイル' },
          { href: `/servers/${server.id}/backup`,  icon: Archive,  label: 'バックアップ' },
          { href: `/servers/${server.id}/settings`,icon: Settings, label: '設定' },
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