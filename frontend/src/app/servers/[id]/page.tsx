'use client'
import { useEffect, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import { motion } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import { serverApi, backupApi, metricsApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import { Terminal, FolderOpen, Archive, Settings, Users, Play, Square, RotateCcw, CheckSquare, Download, RefreshCw, Calendar } from 'lucide-react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { cn, SERVER_TYPE_LABELS, SERVER_TYPE_COLORS, formatBytes, formatDate, extractErrorMessage } from '@/lib/utils'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import api from '@/lib/api'

function toTzLabel(iso: string, tz: string): string {
  if (!iso) return ''
  try {
    return new Intl.DateTimeFormat('ja-JP', {
      timeZone: tz,
      hour:     '2-digit',
      minute:   '2-digit',
    }).format(new Date(iso))
  } catch {
    return iso.slice(11, 16)
  }
}

const STATUS_COLORS: Record<string, string> = {
  running:  'text-green-500',
  stopped:  'text-gray-400',
  starting: 'text-yellow-500',
  stopping: 'text-orange-500',
  crashed:  'text-red-500',
  lost:     'text-orange-400',
}

export default function ServerDetailPage() {
  const { t }    = useI18n()
  const { settings } = useAppSettings()
  const params   = useParams()
  const serverId = params.id as string
  const tz       = settings.timezone || 'Asia/Tokyo'

  const [server,         setServer]         = useState<MinecraftServer | null>(null)
  const [metrics,        setMetrics]        = useState<any[]>([])
  const[backups,        setBackups]        = useState<any[]>([])
  const[loadingServer,  setLoadingServer]  = useState(true)
  const [loadingBackups, setLoadingBackups] = useState(true)
  const [eulaChecked,    setEulaChecked]    = useState(false)
  const [eulaAccepting,  setEulaAccepting]  = useState(false)
  const[creatingBackup, setCreatingBackup] = useState(false)
  const [downloading,    setDownloading]    = useState(false)
  const [runningTasks,   setRunningTasks]   = useState<any[]>([])

  const loadServer = useCallback(async (silent = false) => {
    try {
      const res = await serverApi.get(serverId)
      setServer(res.data)
    } catch { 
      if (!silent) toast.error(t('server_detail.fetch_error')) 
    }
    finally   { setLoadingServer(false) }
  }, [serverId, t])

  const loadMetrics = useCallback(async () => {
    try {
      const res = await metricsApi.get(serverId, 1)
      setMetrics(res.data.metrics.map((m: any) => ({ ...m, time: toTzLabel(m.timestamp, tz) })))
    } catch {}
  }, [serverId, tz])

  useEffect(() => {
    const pollTasks = async () => {
      try {
        const res = await api.get('/tasks/')
        const tasks: any[] = res.data.tasks ??[]
        const serverTasks = tasks.filter(
          (t: any) =>
            t.server_id === serverId &&
            t.status === 'running' &&
            (t.type === 'download' || t.type === 'install'),
        )
        setRunningTasks(serverTasks)
      } catch {}
    }
    pollTasks()
    const timer = setInterval(pollTasks, 2000)
    return () => clearInterval(timer)
  }, [serverId])

  const loadBackups = useCallback(async () => {
    try {
      const res = await backupApi.list(serverId)
      setBackups(res.data.backups ?? [])
    } catch {} finally { setLoadingBackups(false) }
  }, [serverId])

  useEffect(() => {
    loadServer(false); loadMetrics(); loadBackups()
    const timer = setInterval(() => { loadServer(true); loadMetrics() }, 10000)
    return () => clearInterval(timer)
  }, [loadServer, loadMetrics, loadBackups])

  const handleAcceptEula = async () => {
    if (!eulaChecked) { toast.error(t('server_detail.eula_check_error')); return }
    setEulaAccepting(true)
    try {
      await serverApi.acceptEula(serverId)
      toast.success(t('server_detail.eula_success'))
      loadServer(false)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('server_detail.eula_error')))
    } finally { setEulaAccepting(false) }
  }

  const handleDownloadJar = async () => {
    setDownloading(true)
    try {
      await serverApi.downloadJar(serverId)
      toast.success(server?.server_type === 'bedrock'
        ? t('server_detail.dl_success_bedrock')
        : t('server_detail.dl_success_java'))
      setTimeout(() => loadServer(false), 3000)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('server_detail.dl_error')))
    } finally { setDownloading(false) }
  }

  const serverAction = async (fn: () => Promise<any>, msg: string) => {
    try {
      await fn(); toast.success(msg)
      setTimeout(() => loadServer(false), 1500)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('server_detail.action_error')))
      setServer(prev => prev ? { ...prev, status: 'stopped' } : null)
    }
  }

  const createBackup = async () => {
    setCreatingBackup(true)
    try {
      await backupApi.create(serverId)
      toast.success(t('server_detail.backup_started'))
      window.dispatchEvent(new CustomEvent('task-started'))
      setTimeout(loadBackups, 2000)
    } catch (e: any) { toast.error(extractErrorMessage(e, t('server_detail.backup_error'))) }
    finally   { setCreatingBackup(false) }
  }

  const restoreBackup = async (path: string) => {
    if (!confirm(t('server_detail.restore_confirm'))) return
    try {
      window.dispatchEvent(new CustomEvent('task-started'))
      await backupApi.restore(serverId, path)
      toast.success(t('server_detail.restore_success'))
    } catch (e: any) { toast.error(extractErrorMessage(e, t('server_detail.restore_error'))) }
  }

  if (loadingServer) {
    return (
      <AppLayout title="">
        <div className="space-y-4 animate-pulse">
          <div className="h-8 bg-pastel-blue/20 rounded-2xl w-48" />
          <div className="card-puffy p-6 space-y-3">
            <div className="h-4 bg-gray-200 dark:bg-dream-surface rounded-xl w-3/4" />
            <div className="h-4 bg-gray-200 dark:bg-dream-surface rounded-xl w-1/2" />
            <div className="h-4 bg-gray-200 dark:bg-dream-surface rounded-xl w-2/3" />
          </div>
          <div className="card-puffy p-6 h-32 bg-gray-50 dark:bg-dream-surface/50 rounded-3xl" />
        </div>
      </AppLayout>
    )
  }

  if (!server) {
    return (
      <AppLayout title={t('server_detail.title')}>
        <div className="card-puffy p-10 text-center text-gray-400">{t('server_detail.not_found')}</div>
      </AppLayout>
    )
  }

  const isRunning    = server.status === 'running'
  const isStopped    = server.status === 'stopped' || server.status === 'crashed'
  const isProcessing =['starting', 'stopping'].includes(server.status)
  const isBedrock    = server.server_type === 'bedrock'

  const infoItems =[
    { label: t('server_detail.port'),       value: `:${server.port}` },
    { label: t('server_detail.max_memory'), value: server.max_memory },
    isBedrock
      ? { label: t('server_detail.bedrock_version'), value: server.bedrock_version ? `v${server.bedrock_version}` : t('server_detail.fetching') }
      : { label: t('server_detail.java'),            value: `JDK ${server.java_version}` },
    { label: 'EULA', value: server.eula_accepted ? t('server_detail.eula_status_yes') : t('server_detail.eula_status_no') },
  ]

  const QUICK_LINKS =[
    { href: `/servers/${serverId}/console`,  icon: Terminal,   label: t('server_detail.link_console'),  color: 'from-blue-400 to-cyan-400' },
    { href: `/servers/${serverId}/files`,    icon: FolderOpen, label: t('server_detail.link_files'),    color: 'from-yellow-400 to-orange-400' },
    { href: `/servers/${serverId}/backup`,   icon: Archive,    label: t('server_detail.link_backup'),   color: 'from-purple-400 to-pink-400' },
    { href: `/servers/${serverId}/scheduler`,icon: Calendar,   label: t('nav.scheduler'),               color: 'from-yellow-400 to-amber-400' },
    { href: `/servers/${serverId}/players`,  icon: Users,      label: t('server_detail.link_players'),  color: 'from-green-400 to-teal-400' },
    { href: `/servers/${serverId}/settings`, icon: Settings,   label: t('server_detail.link_settings'), color: 'from-gray-400 to-slate-400' },
  ]

  return (
    <AppLayout title={server.display_name || server.name}>
      <div className="space-y-6">

        <div className="card-puffy p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <div className="w-14 h-14 rounded-3xl bg-gradient-to-br from-pastel-blue to-pastel-pink flex items-center justify-center text-3xl shadow-puffy">
                {isBedrock ? '🪨' : server.server_type === 'paper' ? '📄' : server.server_type === 'forge' ? '⚙️' : server.server_type === 'fabric' ? '🧵' : '🌿'}
              </div>
              <div>
                <h2 className="text-xl font-black text-gray-800 dark:text-white">{server.display_name || server.name}</h2>
                <div className="flex items-center gap-2 mt-1 flex-wrap">
                  <span className={cn('text-xs font-bold px-2 py-0.5 rounded-full', SERVER_TYPE_COLORS[server.server_type])}>
                    {SERVER_TYPE_LABELS[server.server_type]}
                  </span>
                  {isBedrock
                    ? server.bedrock_version
                      ? <span className="text-xs text-gray-400 font-mono">v{server.bedrock_version}</span>
                      : <span className="text-xs text-gray-400">{t('server_detail.bedrock_latest')}</span>
                    : <span className="text-xs text-gray-400">{server.mc_version}</span>
                  }
                  <span className={cn('text-xs font-bold', STATUS_COLORS[server.status])}>
                    ● {t(`server.status.${server.status}`) || server.status}
                  </span>
                </div>
              </div>
            </div>

            <div className="flex gap-2 flex-wrap">
              {isStopped && (
                <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                  disabled={!server.eula_accepted || !server.jar_ready || runningTasks.length > 0}
                  onClick={() => serverAction(() => serverApi.start(serverId), t('server_detail.start_success'))}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-green-400 text-white font-bold text-sm shadow-btn disabled:opacity-40 disabled:cursor-not-allowed"
                  title={runningTasks.length > 0 ? t('server_detail.installing_lock') : !server.eula_accepted ? t('server_detail.eula_title') : !server.jar_ready ? t('server_detail.jar_missing_java') : ''}>
                  <Play size={14} fill="currentColor" /> {t('server.action.start')}
                </motion.button>
              )}
              {isRunning && (
                <>
                  <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                    onClick={() => serverAction(() => serverApi.stop(serverId), t('server_detail.stop_success'))}
                    className="flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-red-400 text-white font-bold text-sm shadow-btn">
                    <Square size={14} fill="currentColor" /> {t('server.action.stop')}
                  </motion.button>
                  <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                    onClick={() => serverAction(() => serverApi.restart(serverId), t('server_detail.restart_success'))}
                    className="flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-yellow-400 text-white font-bold text-sm shadow-btn">
                    <RotateCcw size={14} /> {t('server.action.restart')}
                  </motion.button>
                </>
              )}
              {isProcessing && (
                <span className="flex items-center gap-1.5 px-4 py-2 rounded-2xl bg-gray-100 dark:bg-dream-surface text-gray-500 font-bold text-sm">
                  <RefreshCw size={14} className="animate-spin" /> {t('server_detail.processing')}
                </span>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-5">
            {infoItems.map(({ label, value }) => (
              <div key={label} className="bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl px-4 py-3 text-center">
                <p className="text-xs text-gray-400 font-semibold">{label}</p>
                <p className="text-sm font-black text-gray-700 dark:text-white mt-0.5">{value}</p>
              </div>
            ))}
          </div>
        </div>

        {!server.eula_accepted && (
          <div className="card-puffy p-6 border-2 border-pink-200 dark:border-pink-800/40">
            <h3 className="font-black text-gray-800 dark:text-white text-lg mb-3 flex items-center gap-2">
              <CheckSquare size={20} className="text-pink-400" />
              {t('server_detail.eula_title')}
            </h3>
            <p className="text-sm text-gray-500 dark:text-gray-400 mb-4 leading-relaxed">
              <a href="https://aka.ms/MinecraftEULA" target="_blank" rel="noopener noreferrer" className="text-blue-500 underline mx-1 font-semibold">Minecraft EULA</a>
            </p>
            <label className="flex items-start gap-3 cursor-pointer group mb-4">
              <div className="relative mt-0.5">
                <input type="checkbox" checked={eulaChecked} onChange={e => setEulaChecked(e.target.checked)} className="sr-only" />
                <div className={cn('w-6 h-6 rounded-lg border-2 flex items-center justify-center transition-all shadow-btn',
                  eulaChecked ? 'bg-gradient-to-br from-pastel-blue to-pastel-pink border-transparent' : 'border-gray-300 dark:border-dream-border bg-white dark:bg-dream-surface group-hover:border-pink-300')}>
                  {eulaChecked && <span className="text-white text-sm font-black">✓</span>}
                </div>
              </div>
              <span className="text-sm font-semibold text-gray-700 dark:text-gray-200 leading-relaxed">{t('server_detail.eula_agree_label')}</span>
            </label>
            <motion.button whileHover={{ scale: eulaChecked ? 1.03 : 1 }} whileTap={{ scale: eulaChecked ? 0.97 : 1 }}
              disabled={!eulaChecked || eulaAccepting} onClick={handleAcceptEula}
              className="btn-puffy px-6 py-2.5 text-gray-700 font-black text-sm disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2">
              <CheckSquare size={16} />
              {eulaAccepting ? t('server_detail.eula_accepting') : t('server_detail.eula_btn')}
            </motion.button>
          </div>
        )}

        {!server.jar_ready && (
          <div className="card-puffy p-5 border-2 border-yellow-200 dark:border-yellow-800/40 flex items-center gap-4">
            <div className="flex-1">
              <p className="font-black text-gray-800 dark:text-white text-sm">
                {isBedrock ? t('server_detail.jar_missing_bedrock') : t('server_detail.jar_missing_java')}
              </p>
              <p className="text-xs text-gray-500 mt-0.5">
                {isBedrock ? t('server_detail.jar_desc_bedrock') : t('server_detail.jar_desc_java')}
              </p>
            </div>
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} disabled={downloading} onClick={handleDownloadJar}
              className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm flex items-center gap-2 disabled:opacity-50">
              <Download size={14} />
              {downloading ? t('server_detail.downloading') : t('server_detail.download_btn')}
            </motion.button>
          </div>
        )}

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {QUICK_LINKS.map(({ href, icon: Icon, label, color }) => (
            <Link key={href} href={href}>
              <motion.div whileHover={{ y: -3, scale: 1.03 }} whileTap={{ scale: 0.97 }}
                className="card-puffy p-4 flex flex-col items-center gap-2 cursor-pointer text-center">
                <div className={cn('w-10 h-10 rounded-2xl bg-gradient-to-br flex items-center justify-center shadow-btn', color)}>
                  <Icon size={18} className="text-white" />
                </div>
                <span className="text-xs font-black text-gray-600 dark:text-gray-300">{label}</span>
              </motion.div>
            </Link>
          ))}
        </div>

        <div className="card-puffy p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-black text-gray-800 dark:text-white flex items-center gap-2">
              <Archive size={18} className="text-purple-400" />
              {t('server_detail.backup_panel_title')}
            </h3>
            <div className="flex gap-2">
              <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                onClick={createBackup} disabled={creatingBackup}
                className="btn-puffy px-3 py-2 text-gray-700 font-bold text-xs flex items-center gap-1.5 disabled:opacity-70">
                <Archive size={13} />
                {creatingBackup ? t('backup.creating') : t('server_detail.backup_create_btn')}
              </motion.button>
              <Link href={`/servers/${serverId}/backup`}>
                <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
                  className="px-3 py-2 rounded-2xl border-2 border-pastel-blue/40 text-gray-500 font-bold text-xs hover:bg-pastel-blue/10 transition-colors">
                  {t('server_detail.backup_all_link')}
                </motion.button>
              </Link>
            </div>
          </div>

          {loadingBackups ? (
            <div className="text-center py-6 text-gray-400 text-sm">{t('server_detail.backup_loading')}</div>
          ) : backups.length === 0 ? (
            <div className="text-center py-8 text-gray-400">
              <Archive size={32} className="mx-auto mb-2 opacity-30" />
              <p className="text-sm font-semibold">{t('server_detail.backup_empty')}</p>
            </div>
          ) : (
            <div className="space-y-2">
              {backups.slice(0, 3).map(b => (
                <div key={b.path} className="flex items-center justify-between px-4 py-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
                  <div className="flex items-center gap-3 min-w-0">
                    <Archive size={16} className="text-blue-400 flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="font-bold text-sm text-gray-700 dark:text-white truncate">{b.name}</p>
                      <p className="text-xs text-gray-400">{formatDate(b.created_at)} · {formatBytes(b.size_bytes)}</p>
                    </div>
                  </div>
                  <motion.button whileHover={{ scale: 1.08 }} whileTap={{ scale: 0.95 }}
                    onClick={() => restoreBackup(b.path)}
                    className="flex-shrink-0 flex items-center gap-1 px-3 py-1.5 rounded-xl bg-blue-50 dark:bg-blue-900/30 text-blue-500 text-xs font-bold hover:bg-blue-100 transition-colors ml-2">
                    <RotateCcw size={12} /> {t('server_detail.restore_btn')}
                  </motion.button>
                </div>
              ))}
              {backups.length > 3 && (
                <p className="text-center text-xs text-gray-400 pt-1">
                  {t('server_detail.more_backups', { count: backups.length - 3 })} ―
                  <Link href={`/servers/${serverId}/backup`} className="text-blue-400 underline ml-1">{t('server_detail.all_backups_link')}</Link>
                </p>
              )}
            </div>
          )}
        </div>

        <div className="card-puffy p-6">
          <h3 className="font-black text-gray-800 dark:text-white mb-4">{t('server_detail.metrics_title')}</h3>
          {metrics.length === 0 ? (
            <div className="text-center py-10 text-gray-400 text-sm">{t('server_detail.metrics_empty')}</div>
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={metrics}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #BDE0FE' }} />
                <Legend />
                <Line type="monotone" dataKey="cpu_percent"  name={t('server_detail.metrics_cpu')}     stroke="#BDE0FE" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="memory_mb"    name={t('server_detail.metrics_memory')}  stroke="#FFC8DD" strokeWidth={2} dot={false} />
                <Line type="monotone" dataKey="player_count" name={t('server_detail.metrics_players')} stroke="#CDB4DB" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </div>

      </div>
    </AppLayout>
  )
}
