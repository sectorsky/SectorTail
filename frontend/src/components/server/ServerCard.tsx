'use client'

/**
 * EN: Server card component displaying server status, resources, action buttons, and background tasks.
 * JA: 稼働状態、リソース使用量、操作ボタン、およびバックグラウンドタスク進捗を表示するサーバーカード。
 */

import Link from 'next/link'
import { motion } from 'framer-motion'
import { MinecraftServer } from '@/types'
import { Play, Square, RotateCcw, Settings, Terminal, RefreshCw, Trash2, Zap } from 'lucide-react'
import { serverApi } from '@/lib/api'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { extractErrorMessage } from '@/lib/utils'
import { useState } from 'react'
import { useTaskPoller } from '@/components/TaskOverlay'
// アイコン描画を ServerIcon コンポーネントに集約。
// server-icon.png があればそれを、無ければエディション別 SVG を表示する。
import ServerIcon from '@/components/server/ServerIcon'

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

// サーバーアイコン描画は lib/serverIcon.ts の
// SERVER_TYPE_ICONS に移設した (詳細画面・ファイル管理画面と共通利用するため)。

export default function ServerCard({ server, onRefresh, onDelete }: Props) {
  const { t } = useI18n()
  const { tasks } = useTaskPoller()
  // [今回追加] サーバーライフサイクル / 削除権限に基づくボタン表示制御。
  //   バックエンドの require_server_permission が最終防御であり、
  //   ここでの制御は UI 上の見た目 (非表示) のみを担う。
  // サーバー依存権限は hasServerPermission (対象サーバー単位評価) で判定し、
  //   ロール由来の全許可より個別 deny (例: サーバー1 のみ起動拒否) を優先させる。
  const { hasServerPermission } = useAuth()
  const canStart = hasServerPermission(PERM.LIFECYCLE_START, server.id)
  const canStop = hasServerPermission(PERM.LIFECYCLE_STOP, server.id)
  const canRestart = hasServerPermission(PERM.LIFECYCLE_RESTART, server.id)
  const canForceKill = hasServerPermission(PERM.LIFECYCLE_FORCE_STOP, server.id)
  const canDelete = hasServerPermission(PERM.SERVER_DELETE, server.id)
  const [actionLoading, setActionLoading] = useState<'start' | 'stop' | 'restart' | 'force_kill' | null>(null)

  // EN: Checks for running install, download, or import background tasks. JA: 実行中のインストール・ダウンロード・インポートタスクの有無を確認。
  const runningTask = tasks.find(t => t.server_id === server.id && t.status === 'running' && (t.type === 'download' || t.type === 'install' || t.type === 'import'))
  const isInstalling = !!runningTask

  const statusColor = isInstalling 
    ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400' 
    : (STATUS_COLORS[server.status] ?? STATUS_COLORS.stopped)
    
  const statusLabel = isInstalling
    // EN: Extraction progress label for import tasks. JA: インポートタスク用の展開中進捗ラベル。
    ? (runningTask.type === 'install'
        ? t('tasks.phase_installing')
        : runningTask.type === 'import'
          ? t('tasks.phase_extracting')
          : t('tasks.phase_downloading'))
    : (t(`server.status.${server.status}`) || server.status)

  // EN: Resolves localized display name for server type with raw fallback. JA: サーバー種別のローカライズ表示名解決。
  const serverTypeLabel = t(`server.type.${server.server_type}`) || server.server_type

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
      // EN: Re-synchronizes frontend state on action failure. JA: アクション失敗時に最新状態へ再同期。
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

  const forceKill = async (e: React.MouseEvent) => {
    e.preventDefault()
    if (!confirm(t('server_detail.force_kill_confirm'))) return
    // 強制終了も actionLoading で二重送信を防ぐ
    setActionLoading('force_kill')
    try {
      await serverApi.forceKill(server.id)
      toast.success(t('server_detail.force_kill_success'))
      onRefresh()
      setTimeout(onRefresh, 1500)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.force_kill_error'), t))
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
          {/* アイコン描画を ServerIcon に統一。
              server-icon.png が存在すればそれを優先し、無い場合はエディション別
              SVG (従来の TYPE_ICONS と同じ見た目) を表示する。 */}
          <ServerIcon server={server} size={56} className="rounded-2xl" />

          <div className="flex-1 min-w-0">
            <div className="flex items-start justify-between gap-2 flex-wrap">
              <div>
                <h3 className="font-black text-gray-800 dark:text-white text-lg leading-none truncate">
                  {server.display_name || server.name}
                </h3>
                <p className="text-xs text-gray-400 mt-0.5 font-mono">
                  {/* 生の server_type ではなく i18n 済みの種別名
                      (詳細画面と同一) を表示する。 */}
                  {serverTypeLabel} {server.server_type === 'bedrock' ? (server.bedrock_version ? `· v${server.bedrock_version}` : `· ${t('server_detail.bedrock_latest') || 'Latest'}`) : (server.mc_version && `· ${server.mc_version}`)} · :{server.port}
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

            {/* ハードコードされていた日本語フォールバック
                ('ディレクトリが見つかりません') を廃止。
                servers.ghost_warning は ja_JP / en_US 両辞書に登録済みのため、
                t() のみで両言語に対応できる。 */}
            {server.status === 'lost' && (
              <p className="mt-1 text-xs text-purple-500 font-semibold">⚠️ {t('servers.ghost_warning')}</p>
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
        {/* [今回追加] 起動ボタンは server.lifecycle.start 権限保持時のみ表示。
            権限が無い場合はボタン自体を描画しない (無効化ではなく非表示)。 */}
        {(server.status === 'stopped' || server.status === 'crashed') && !isInstalling && canStart ? (
          <button
            type="button"
            onClick={(e) => { e.preventDefault(); e.stopPropagation(); start(e); }}
            disabled={!!actionLoading || !server.jar_ready || !server.eula_accepted}
            className="flex items-center gap-1.5 px-4 py-2 btn-puffy btn-puffy-green text-gray-700 font-bold text-sm rounded-2xl disabled:opacity-50 min-w-[80px] justify-center cursor-pointer relative z-10"
          >
            {actionLoading === 'start'
              ? <RefreshCw size={14} className="animate-spin" />
              : <Play size={14} />
            }
            {actionLoading === 'start' ? t('server_detail.processing') : t('server.action.start')}
          </button>
        ) : server.status === 'running' && !isInstalling && (canStop || canRestart || canForceKill) ? (
          <>
            {canStop && (
              <button
                type="button"
                onClick={(e) => { e.preventDefault(); e.stopPropagation(); stop(e); }}
                disabled={!!actionLoading}
                className="flex items-center gap-1.5 px-4 py-2 btn-puffy btn-puffy-pink text-gray-700 font-bold text-sm rounded-2xl disabled:opacity-50 min-w-[80px] justify-center cursor-pointer relative z-10"
              >
                {actionLoading === 'stop'
                  ? <RefreshCw size={14} className="animate-spin" />
                  : <Square size={14} />
                }
                {actionLoading === 'stop' ? t('server_detail.processing') : t('server.action.stop')}
              </button>
            )}
            {canRestart && (
              <button
                type="button"
                onClick={(e) => { e.preventDefault(); e.stopPropagation(); restart(e); }}
                disabled={!!actionLoading}
                className="flex items-center gap-1.5 px-4 py-2 btn-puffy text-gray-700 font-bold text-sm rounded-2xl disabled:opacity-50 min-w-[90px] justify-center cursor-pointer relative z-10"
              >
                {actionLoading === 'restart'
                  ? <RefreshCw size={14} className="animate-spin" />
                  : <RotateCcw size={14} />
                }
                {actionLoading === 'restart' ? t('server_detail.processing') : t('server.action.restart')}
              </button>
            )}
            {canForceKill && (
              <button
                type="button"
                onClick={(e) => {
                  e.preventDefault()
                  e.stopPropagation()
                  forceKill(e)
                }}
                disabled={!!actionLoading}
                className="flex items-center gap-1.5 px-4 py-2 btn-puffy btn-puffy-violet text-gray-700 font-bold text-sm rounded-2xl disabled:opacity-50 min-w-[100px] justify-center cursor-pointer relative z-10"
              >
                {actionLoading === 'force_kill'
                  ? <RefreshCw size={14} className="animate-spin" />
                  : <Zap size={14} />
                }
                {actionLoading === 'force_kill' ? t('server_detail.processing') : t('server.action.force_kill')}
              </button>
            )}
          </>
        ) : (
          (isInstalling || server.status === 'starting' || server.status === 'stopping') && (
            <div className="flex items-center gap-2">
              <span className="flex items-center gap-1.5 text-xs text-gray-400 font-semibold px-2 animate-pulse">
                <RefreshCw size={12} className="animate-spin" />
                {t('server_detail.processing')}
              </span>
              {canForceKill && !isInstalling && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.preventDefault()
                    e.stopPropagation()
                    forceKill(e)
                  }}
                  disabled={actionLoading === 'force_kill'}
                  className="flex items-center gap-1.5 px-3 py-1.5 btn-puffy btn-puffy-violet text-gray-700 font-bold text-xs rounded-xl disabled:opacity-50 cursor-pointer relative z-10"
                >
                  {actionLoading === 'force_kill' ? <RefreshCw size={12} className="animate-spin" /> : <Zap size={12} />}
                  {t('server.action.force_kill')}
                </button>
              )}
            </div>
          )
        )}

        <div className="ml-auto flex gap-1">
          {/* [今回追加] 削除ボタン (server.delete 権限保持時のみ表示)。
              従来は onDelete が渡されていてもカード上に導線が無かったため、
              権限制御と合わせて削除ボタンを追加する。 */}
          {canDelete && onDelete && (
            <button
              onClick={(e) => { e.preventDefault(); onDelete() }}
              className="p-2 rounded-xl hover:bg-red-50 dark:hover:bg-red-900/30 transition-colors"
              title={t('servers.delete_modal_title')}
            >
              <Trash2 size={16} className="text-red-400" />
            </button>
          )}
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
