'use client'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { MinecraftServer } from '@/types'
import { Play, Square, RotateCcw, Settings, Terminal, RefreshCw } from 'lucide-react'
import { serverApi } from '@/lib/api'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { useState } from 'react'
import { useTaskPoller } from '@/components/TaskOverlay'

interface Props {
  server: MinecraftServer
  onRefresh: () => void
  onDelete?: () => void
}

const STATUS_COLORS: Record<string, string> = {
  running:  'bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400',
  stopped:  'bg-gray-100 text-gray-500 dark:bg-dream-surface dark:text-gray-400',
  starting: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900/30 dark:text-yellow-400',
  stopping: 'bg-orange-100 text-orange-600 dark:bg-orange-900/30 dark:text-orange-400',
  crashed:  'bg-red-100 text-red-600 dark:bg-red-900/30 dark:text-red-400',
  lost:     'bg-purple-100 text-purple-600 dark:bg-purple-900/30 dark:text-purple-400',
}

const TYPE_ICONS: Record<string, string> = {
  vanilla:  '/images/icon-vanilla.svg',
  paper:    '/images/icon-paper.svg',
  spigot:   '/images/icon-paper.svg',
  forge:    '/images/icon-forge.svg',
  neoforge: '/images/icon-neoforge.svg',
  fabric:   '/images/icon-fabric.svg',
  bedrock:  '/images/icon-bedrock.svg',
}

export default function ServerCard({ server, onRefresh, onDelete }: Props) {
  const { t } = useI18n()
  const { tasks } = useTaskPoller()
  const [actionLoading, setActionLoading] = useState<'start' | 'stop' | 'restart' | null>(null)

  // [Fix②] インストール・ダウンロード中のタスクがあるか確認
  const runningTask = tasks.find(t => t.server_id === server.id && t.status === 'running' && (t.type === 'download' || t.type === 'install'))
  const isInstalling = !!runningTask

  const statusColor = isInstalling 
    ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400' 
    : (STATUS_COLORS[server.status] ?? STATUS_COLORS.stopped)
    
  const statusLabel = isInstalling
    ? (runningTask.type === 'install' ? t('tasks.phase_installing') : t('tasks.phase_downloading'))
    : (t(`server.status.${server.status}`) || server.status)

  const iconSrc = TYPE_ICONS[server.server_type] || '/images/icon-grass.svg'

  const start = async (e: React.MouseEvent) => {
    e.preventDefault()
    if (actionLoading) return
    setActionLoading('start')
    try {
      await serverApi.start(server.id)
      toast.success(t('server_detail.start_success'))
      setTimeout(onRefresh, 1500)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || t('server_detail.action_error'))
      // [Fix④] 失敗時にフロントエンド側でも状態を自己修復する
      onRefresh()
    } finally {
      setActionLoading(null)
    }
  }

  const stop = async (e: React.MouseEvent) => {
    e.preventDefault()
    if (actionLoading) return
    setActionLoading('stop')
    try {
      await serverApi.stop(server.id)
      toast.success(t('server_detail.stop_success'))
      setTimeout(onRefresh, 1500)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || t('server_detail.action_error'))
      onRefresh()
    } finally {
      setActionLoading(null)
    }
  }

  const restart = async (e: React.MouseEvent) => {
    e.preventDefault()
    if (actionLoading) return
    setActionLoading('restart')
    try {
      await serverApi.restart(server.id)
      toast.success(t('server_detail.restart_success'))
      setTimeout(onRefresh, 1500)
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || t('server_detail.action_error'))
      onRefresh()
    } finally {
      setActionLoading(null)
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -4, scale: 1.02 }}
      whileTap={{ scale: 0.96 }}
      className="card-puffy p-5 hover:shadow-puffy-dark transition-shadow"
    >
      <Link href={`/servers/${server.id}`} className="block">
        <div className="flex items-start gap-4">
          <div className="w-14 h-14 rounded-2xl overflow-hidden bg-pastel-blue/20 flex items-center justify-center flex-shrink-0 shadow-btn">
            <img
              src={iconSrc}
              alt={server.server_type}
              width={56}
              height={56}
              className="w-full h-full object-cover"
              onError={(e) => { (e.target as HTMLImageElement).style.display = 'none' }}
            />
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex items-start justify-between gap-2 flex-wrap">
              <div>
                <h3 className="font-black text-gray-800 dark:text-white text-lg leading-none truncate">
                  {server.display_name || server.name}
                </h3>
                <p className="text-xs text-gray-400 mt-0.5 font-mono">
                  {server.server_type} {server.server_type === 'bedrock' ? (server.bedrock_version ? `· v${server.bedrock_version}` : `· ${t('server_detail.bedrock_latest') || 'Latest'}`) : (server.mc_version && `· ${server.mc_version}`)} · :{server.port}
                </p>
              </div>
              <span className={`text-xs font-bold px-3 py-1 rounded-full flex items-center gap-1.5 flex-shrink-0 ${statusColor}`}>
                <span className={`w-1.5 h-1.5 rounded-full ${
                  server.status === 'running' || isInstalling ? 'bg-green-500 animate-pulse' :
                  server.status === 'crashed' ? 'bg-red-500 animate-pulse' : 'bg-current'
                }`} />
                {statusLabel}
              </span>
            </div>

            {server.status === 'running' && !isInstalling && (
              <div className="mt-2 flex items-center gap-3 text-xs text-gray-500">
                <span>📍 {t('server_detail.port')} {server.port}</span>
                <span>💾 {server.max_memory}</span>
              </div>
            )}

            {server.status === 'lost' && (
              <p className="mt-1 text-xs text-purple-500 font-semibold">⚠️ {t('servers.ghost_warning') || 'ディレクトリが見つかりません'}</p>
            )}
            {!server.eula_accepted && server.status !== 'lost' && (
              <p className="mt-1 text-xs text-orange-500 font-semibold">⚠️ EULA{t('server_detail.eula_status_no')}</p>
            )}
            {!server.jar_ready && server.status === 'stopped' && !isInstalling && (
              <p className="mt-1 text-xs text-yellow-600 font-semibold">
                {server.server_type === 'bedrock'
                  ? `⏳ ${t('servers.bedrock_binary_loading')}`
                  : `⏳ JAR ${t('common.loading')}`
                }
              </p>
            )}
          </div>
        </div>
      </Link>

      <div className="flex items-center gap-2 mt-4 flex-wrap">
        {(server.status === 'stopped' || server.status === 'crashed') && !isInstalling ? (
          <button
            onClick={start}
            disabled={!!actionLoading || !server.jar_ready || !server.eula_accepted}
            className="flex items-center gap-1.5 px-4 py-2 btn-puffy btn-puffy-green text-gray-700 font-bold text-sm rounded-2xl disabled:opacity-50 min-w-[80px] justify-center"
          >
            {actionLoading === 'start'
              ? <RefreshCw size={14} className="animate-spin" />
              : <Play size={14} />
            }
            {actionLoading === 'start' ? t('server_detail.processing') : t('server.action.start')}
          </button>
        ) : server.status === 'running' && !isInstalling ? (
          <>
            <button
              onClick={stop}
              disabled={!!actionLoading}
              className="flex items-center gap-1.5 px-4 py-2 btn-puffy btn-puffy-pink text-gray-700 font-bold text-sm rounded-2xl disabled:opacity-50 min-w-[80px] justify-center"
            >
              {actionLoading === 'stop'
                ? <RefreshCw size={14} className="animate-spin" />
                : <Square size={14} />
              }
              {actionLoading === 'stop' ? t('server_detail.processing') : t('server.action.stop')}
            </button>
            <button
              onClick={restart}
              disabled={!!actionLoading}
              className="flex items-center gap-1.5 px-4 py-2 btn-puffy text-gray-700 font-bold text-sm rounded-2xl disabled:opacity-50 min-w-[90px] justify-center"
            >
              {actionLoading === 'restart'
                ? <RefreshCw size={14} className="animate-spin" />
                : <RotateCcw size={14} />
              }
              {actionLoading === 'restart' ? t('server_detail.processing') : t('server.action.restart')}
            </button>
          </>
        ) : (
          <span className="text-xs text-gray-400 font-semibold px-2 animate-pulse">
            {isInstalling ? t('server_detail.processing') : t('server_detail.processing')}
          </span>
        )}

        <div className="ml-auto flex gap-1">
          <Link
            href={`/servers/${server.id}/console`}
            className="p-2 rounded-xl hover:bg-pastel-blue/20 transition-colors"
            title={t('server_detail.link_console')}
          >
            <Terminal size={16} className="text-gray-500" />
          </Link>
          <Link
            href={`/servers/${server.id}/settings`}
            className="p-2 rounded-xl hover:bg-pastel-blue/20 transition-colors"
            title={t('server_detail.link_settings')}
          >
            <Settings size={16} className="text-gray-500" />
          </Link>
        </div>
      </div>
    </motion.div>
  )
}
