'use client'
import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import { motion } from 'framer-motion'
import { CheckSquare, Download, Play, RefreshCw, RotateCcw, Square } from 'lucide-react'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import ServerBackupQuickPanel from '@/components/server/ServerBackupQuickPanel'
import ServerMetricsPanel from '@/components/server/ServerMetricsPanel'
import ServerQuickLinks from '@/components/server/ServerQuickLinks'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import api, { backupApi, metricsApi, serverApi } from '@/lib/api'
import { cn, extractErrorMessage, SERVER_TYPE_COLORS, SERVER_TYPE_LABELS } from '@/lib/utils'
import { Backup, MinecraftServer } from '@/types'

function toTzLabel(iso: string, tz: string): string {
  if (!iso) return ''
  try {
    return new Intl.DateTimeFormat('ja-JP', { timeZone: tz, hour: '2-digit', minute: '2-digit' }).format(new Date(iso))
  } catch {
    return iso.slice(11, 16)
  }
}

const STATUS_COLORS: Record<string, string> = {
  running: 'text-green-500',
  stopped: 'text-gray-400',
  starting: 'text-yellow-500',
  stopping: 'text-orange-500',
  crashed: 'text-red-500',
  lost: 'text-orange-400',
}

export default function ServerDetailPage() {
  const { t } = useI18n()
  const { settings } = useAppSettings()
  const params = useParams()
  const serverId = params.id as string
  const tz = settings.timezone || 'Asia/Tokyo'

  const [server, setServer] = useState<MinecraftServer | null>(null)
  const [metrics, setMetrics] = useState<any[]>([])
  const [backups, setBackups] = useState<Backup[]>([])
  const [loadingServer, setLoadingServer] = useState(true)
  const [loadingBackups, setLoadingBackups] = useState(true)
  const [eulaChecked, setEulaChecked] = useState(false)
  const [eulaAccepting, setEulaAccepting] = useState(false)
  const [creatingBackup, setCreatingBackup] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [runningTasks, setRunningTasks] = useState<any[]>([])

  const loadServer = useCallback(async (silent = false) => {
    try {
      const res = await serverApi.get(serverId)
      setServer(res.data)
    } catch {
      if (!silent) toast.error(t('server_detail.fetch_error'))
    } finally {
      setLoadingServer(false)
    }
  }, [serverId, t])

  const loadMetrics = useCallback(async () => {
    try {
      const res = await metricsApi.get(serverId, 1)
      setMetrics(res.data.metrics.map((item: any) => ({ ...item, time: toTzLabel(item.timestamp, tz) })))
    } catch {}
  }, [serverId, tz])

  const loadBackups = useCallback(async () => {
    try {
      const res = await backupApi.list(serverId)
      setBackups(res.data.backups ?? [])
    } catch {
    } finally {
      setLoadingBackups(false)
    }
  }, [serverId])

  useEffect(() => {
    const pollTasks = async () => {
      try {
        const res = await api.get('/tasks/')
        const tasks: any[] = res.data.tasks ?? []
        setRunningTasks(tasks.filter((item) => item.server_id === serverId && item.status === 'running' && ['download', 'install'].includes(item.type)))
      } catch {}
    }
    pollTasks()
    const timer = setInterval(pollTasks, 2000)
    return () => clearInterval(timer)
  }, [serverId])

  useEffect(() => {
    loadServer(false)
    loadMetrics()
    loadBackups()
    const timer = setInterval(() => {
      loadServer(true)
      loadMetrics()
    }, 10000)
    return () => clearInterval(timer)
  }, [loadBackups, loadMetrics, loadServer])

  const handleAcceptEula = async () => {
    if (!eulaChecked) return toast.error(t('server_detail.eula_check_error'))
    setEulaAccepting(true)
    try {
      await serverApi.acceptEula(serverId)
      toast.success(t('server_detail.eula_success'))
      loadServer(false)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.eula_error')))
    } finally {
      setEulaAccepting(false)
    }
  }

  const handleDownloadJar = async () => {
    setDownloading(true)
    try {
      await serverApi.downloadJar(serverId)
      toast.success(server?.server_type === 'bedrock' ? t('server_detail.dl_success_bedrock') : t('server_detail.dl_success_java'))
      setTimeout(() => loadServer(false), 3000)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.dl_error')))
    } finally {
      setDownloading(false)
    }
  }

  const serverAction = async (fn: () => Promise<any>, message: string) => {
    try {
      await fn()
      toast.success(message)
      setTimeout(() => loadServer(false), 1500)
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.action_error')))
      setServer((prev) => (prev ? { ...prev, status: 'stopped' } : null))
    }
  }

  const restoreBackup = async (path: string) => {
    if (!confirm(t('server_detail.restore_confirm'))) return
    try {
      window.dispatchEvent(new CustomEvent('task-started'))
      await backupApi.restore(serverId, path)
      toast.success(t('server_detail.restore_success'))
    } catch (error: any) {
      toast.error(extractErrorMessage(error, t('server_detail.restore_error')))
    }
  }

  if (loadingServer) return <AppLayout title=""><LoadingSpinner className="py-16" /></AppLayout>
  if (!server) return <AppLayout title={t('server_detail.title')}><div className="card-puffy p-10 text-center text-gray-400">{t('server_detail.not_found')}</div></AppLayout>

  const isRunning = server.status === 'running'
  const isStopped = ['stopped', 'crashed'].includes(server.status)
  const isProcessing = ['starting', 'stopping'].includes(server.status)
  const isBedrock = server.server_type === 'bedrock'
  const infoItems = [
    { label: t('server_detail.port'), value: `:${server.port}` },
    { label: t('server_detail.max_memory'), value: server.max_memory },
    isBedrock ? { label: t('server_detail.bedrock_version'), value: server.bedrock_version ? `v${server.bedrock_version}` : t('server_detail.fetching') } : { label: t('server_detail.java'), value: `JDK ${server.java_version}` },
    { label: 'EULA', value: server.eula_accepted ? t('server_detail.eula_status_yes') : t('server_detail.eula_status_no') },
  ]

  return (
    <AppLayout title={server.display_name || server.name}>
      <div className="space-y-6">
        <div className="card-puffy p-6">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div className="flex items-center gap-4">
              <div className="flex h-14 w-14 items-center justify-center rounded-3xl bg-gradient-to-br from-pastel-blue to-pastel-pink text-3xl shadow-puffy">
                {isBedrock ? '🪨' : server.server_type === 'paper' ? '📄' : server.server_type === 'forge' ? '⚙️' : server.server_type === 'fabric' ? '🧵' : '🌿'}
              </div>
              <div>
                <h2 className="text-xl font-black text-gray-800 dark:text-white">{server.display_name || server.name}</h2>
                <div className="mt-1 flex flex-wrap items-center gap-2">
                  <span className={cn('rounded-full px-2 py-0.5 text-xs font-bold', SERVER_TYPE_COLORS[server.server_type])}>{SERVER_TYPE_LABELS[server.server_type]}</span>
                  <span className="text-xs text-gray-400">{isBedrock ? (server.bedrock_version ? `v${server.bedrock_version}` : t('server_detail.bedrock_latest')) : server.mc_version}</span>
                  <span className={cn('text-xs font-bold', STATUS_COLORS[server.status])}>● {t(`server.status.${server.status}`) || server.status}</span>
                </div>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {isStopped && <ActionButton disabled={!server.eula_accepted || !server.jar_ready || runningTasks.length > 0} onClick={() => serverAction(() => serverApi.start(serverId), t('server_detail.start_success'))} tone="green"><Play size={14} fill="currentColor" /> {t('server.action.start')}</ActionButton>}
              {isRunning && <>
                <ActionButton onClick={() => serverAction(() => serverApi.stop(serverId), t('server_detail.stop_success'))} tone="red"><Square size={14} fill="currentColor" /> {t('server.action.stop')}</ActionButton>
                <ActionButton onClick={() => serverAction(() => serverApi.restart(serverId), t('server_detail.restart_success'))} tone="yellow"><RotateCcw size={14} /> {t('server.action.restart')}</ActionButton>
              </>}
              {isProcessing && <span className="flex items-center gap-1.5 rounded-2xl bg-gray-100 px-4 py-2 text-sm font-bold text-gray-500 dark:bg-dream-surface"><RefreshCw size={14} className="animate-spin" /> {t('server_detail.processing')}</span>}
            </div>
          </div>
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {infoItems.map(({ label, value }) => <InfoCard key={label} label={label} value={value} />)}
          </div>
        </div>

        {!server.eula_accepted && <div className="card-puffy border-2 border-pink-200 p-6 dark:border-pink-800/40">
          <h3 className="mb-3 flex items-center gap-2 text-lg font-black text-gray-800 dark:text-white"><CheckSquare size={20} className="text-pink-400" />{t('server_detail.eula_title')}</h3>
          <p className="mb-4 text-sm text-gray-500 dark:text-gray-400"><a href="https://aka.ms/MinecraftEULA" target="_blank" rel="noopener noreferrer" className="mx-1 font-semibold text-blue-500 underline">Minecraft EULA</a></p>
          <label className="group mb-4 flex cursor-pointer items-start gap-3"><input type="checkbox" checked={eulaChecked} onChange={(e) => setEulaChecked(e.target.checked)} className="sr-only" /><div className={cn('mt-0.5 flex h-6 w-6 items-center justify-center rounded-lg border-2 shadow-btn', eulaChecked ? 'border-transparent bg-gradient-to-br from-pastel-blue to-pastel-pink' : 'border-gray-300 bg-white group-hover:border-pink-300 dark:border-dream-border dark:bg-dream-surface')}>{eulaChecked && <span className="text-sm font-black text-white">✓</span>}</div><span className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('server_detail.eula_agree_label')}</span></label>
          <motion.button whileHover={{ scale: eulaChecked ? 1.03 : 1 }} whileTap={{ scale: eulaChecked ? 0.97 : 1 }} disabled={!eulaChecked || eulaAccepting} onClick={handleAcceptEula} className="btn-puffy flex items-center gap-2 px-6 py-2.5 text-sm font-black text-gray-700 disabled:cursor-not-allowed disabled:opacity-40"><CheckSquare size={16} />{eulaAccepting ? t('server_detail.eula_accepting') : t('server_detail.eula_btn')}</motion.button>
        </div>}

        {!server.jar_ready && <div className="card-puffy flex items-center gap-4 border-2 border-yellow-200 p-5 dark:border-yellow-800/40"><div className="flex-1"><p className="text-sm font-black text-gray-800 dark:text-white">{isBedrock ? t('server_detail.jar_missing_bedrock') : t('server_detail.jar_missing_java')}</p><p className="mt-0.5 text-xs text-gray-500">{isBedrock ? t('server_detail.jar_desc_bedrock') : t('server_detail.jar_desc_java')}</p></div><motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} disabled={downloading} onClick={handleDownloadJar} className="btn-puffy flex items-center gap-2 px-4 py-2 text-sm font-bold text-gray-700 disabled:opacity-50"><Download size={14} />{downloading ? t('server_detail.downloading') : t('server_detail.download_btn')}</motion.button></div>}

        <ServerQuickLinks serverId={serverId} t={t} />
        <ServerBackupQuickPanel backups={backups} creatingBackup={creatingBackup} loadingBackups={loadingBackups} serverId={serverId} setCreatingBackup={setCreatingBackup} t={t} onRestore={restoreBackup} />
        <ServerMetricsPanel metrics={metrics} t={t} />
      </div>
    </AppLayout>
  )
}

function ActionButton({ children, disabled, onClick, tone }: { children: React.ReactNode, disabled?: boolean, onClick: () => void, tone: 'green' | 'red' | 'yellow' }) {
  const colors = {
    green: 'bg-green-400 text-white',
    red: 'bg-red-400 text-white',
    yellow: 'bg-yellow-400 text-white',
  }
  return <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} disabled={disabled} onClick={onClick} className={cn('flex items-center gap-1.5 rounded-2xl px-4 py-2 text-sm font-bold shadow-btn disabled:cursor-not-allowed disabled:opacity-40', colors[tone])}>{children}</motion.button>
}

function InfoCard({ label, value }: { label: string, value: string }) {
  return <div className="rounded-2xl bg-pastel-blue/10 px-4 py-3 text-center dark:bg-dream-surface"><p className="text-xs font-semibold text-gray-400">{label}</p><p className="mt-0.5 text-sm font-black text-gray-700 dark:text-white">{value}</p></div>
}
