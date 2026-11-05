'use client';

/**
 * EN: System dashboard page displaying real-time server statuses, host resource usage, and quick actions.
 * JA: リアルタイムサーバー稼働状態、ホストリソース使用率、およびクイック操作を表示するダッシュボードページ。
 */

import { useEffect, useState, useCallback } from 'react'
import { motion } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import { serverApi } from '@/lib/api'
import { MinecraftServer, SystemInfo } from '@/types'
import { Server, Cpu, HardDrive, MemoryStick } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

function StatCard({ icon: Icon, label, value, sub, color }: any) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="card-puffy p-5"
    >
      <div className="flex items-center gap-4">
        <div className={`w-12 h-12 rounded-2xl flex items-center justify-center shadow-btn ${color}`}>
          <Icon size={22} className="text-white" />
        </div>
        <div>
          <p className="text-sm text-gray-500 dark:text-gray-400 font-semibold">{label}</p>
          <p className="text-2xl font-black text-gray-800 dark:text-white">{value}</p>
          {sub && <p className="text-xs text-gray-400">{sub}</p>}
        </div>
      </div>
    </motion.div>
  )
}

export default function DashboardPage() {
  const { t } = useI18n()
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [sysInfo, setSysInfo] = useState<SystemInfo | null>(null)

  const load = useCallback(async (silent = false) => {
    try {
      const [sv, sys] = await Promise.all([serverApi.list(), serverApi.systemInfo()])
      setServers(sv.data)
      setSysInfo(sys.data)
    } catch {}
  }, [])

  useEffect(() => {
    load(false)
    const timer = setInterval(() => load(true), 10000)
    return () => clearInterval(timer)
  }, [load])

  const running = servers.filter(s => s.status === 'running').length

  return (
    <AppLayout requiredPermission="menu.dashboard.read" title={t('dashboard.title')}>
      <div className="space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            icon={Server}
            label={t('dashboard.running_servers')}
            value={`${running}/${servers.length}`}
            color="bg-gradient-to-br from-pastel-blue to-blue-400"
          />
          <StatCard
            icon={Cpu}
            label={t('dashboard.cpu_usage')}
            value={`${sysInfo?.cpu_percent?.toFixed(1) ?? 0}%`}
            color="bg-gradient-to-br from-pastel-pink to-pink-400"
          />
          <StatCard
            icon={MemoryStick}
            label={t('dashboard.memory_usage')}
            value={`${sysInfo?.memory_percent?.toFixed(1) ?? 0}%`}
            sub={`${((sysInfo?.memory_used_mb ?? 0) / 1024).toFixed(1)} / ${((sysInfo?.memory_total_mb ?? 0) / 1024).toFixed(1)} GB`}
            color="bg-gradient-to-br from-pastel-purple to-purple-400"
          />
          <StatCard
            icon={HardDrive}
            label={t('dashboard.disk_usage')}
            value={`${sysInfo?.disk_percent?.toFixed(1) ?? 0}%`}
            sub={`${sysInfo?.disk_used_gb?.toFixed(1) ?? 0} / ${sysInfo?.disk_total_gb?.toFixed(1) ?? 0} GB`}
            color="bg-gradient-to-br from-pastel-green to-green-400"
          />
        </div>

        {sysInfo && (
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white mb-4">
              {t('dashboard.system_resources')}
            </h2>
            <div className="space-y-4">
              {[
                { labelKey: 'dashboard.cpu',    value: sysInfo.cpu_percent },
                { labelKey: 'dashboard.memory', value: sysInfo.memory_percent },
                { labelKey: 'dashboard.disk',   value: sysInfo.disk_percent },
              ].map(({ labelKey, value }) => (
                <div key={labelKey}>
                  <div className="flex justify-between text-sm font-semibold mb-1">
                    <span className="text-gray-600 dark:text-gray-300">{t(labelKey)}</span>
                    <span className="text-gray-500">{value.toFixed(1)}%</span>
                  </div>
                  <div className="h-3 bg-gray-100 dark:bg-dream-surface rounded-full overflow-hidden">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${value}%` }}
                      transition={{ duration: 1, ease: 'easeOut' }}
                      className="h-full progress-bar rounded-full"
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white mb-4">
            {t('dashboard.server_list')}
          </h2>
          {servers.length === 0 ? (
            <div className="text-center py-10 text-gray-400">
              <Server size={48} className="mx-auto mb-3 opacity-30" />
              <p className="font-semibold">{t('dashboard.no_servers')}</p>
              <p className="text-sm mt-1">{t('dashboard.no_servers_hint')}</p>
            </div>
          ) : (
            <div className="space-y-2">
              {servers.map(s => (
                <div
                  key={s.id}
                  className="flex items-center justify-between p-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl"
                >
                  <div className="flex items-center gap-3">
                    <span className={`status-dot ${s.status}`} />
                    <span className="font-bold text-gray-700 dark:text-white">
                      {s.display_name || s.name}
                    </span>
                    <span className="text-xs text-gray-400">:{s.port}</span>
                  </div>
                  <span className={`text-xs font-bold px-3 py-1 rounded-full ${
                    s.status === 'running'
                      ? 'bg-green-100 text-green-700'
                      : 'bg-gray-100 text-gray-500'
                  }`}>
                    {t(`server.status.${s.status}`) || (s.status === 'running' ? t('server.status.running') : t('server.status.stopped'))}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
