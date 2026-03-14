'use client'
import { useEffect, useState, useCallback } from 'react'
import { motion } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import { serverApi } from '@/lib/api'
import { MinecraftServer, SystemInfo } from '@/types'
import { Server, Cpu, HardDrive, MemoryStick } from 'lucide-react'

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
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [sysInfo, setSysInfo] = useState<SystemInfo | null>(null)

  const load = useCallback(async () => {
    try {
      const [sv, sys] = await Promise.all([serverApi.list(), serverApi.systemInfo()])
      setServers(sv.data)
      setSysInfo(sys.data)
    } catch {}
  }, [])

  useEffect(() => {
    load()
    const t = setInterval(load, 10000)
    return () => clearInterval(t)
  }, [load])

  const running = servers.filter(s => s.status === 'running').length

  return (
    <AppLayout title="ダッシュボード">
      <div className="space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard icon={Server}      label="稼働中サーバー"   value={`${running}/${servers.length}`}     color="bg-gradient-to-br from-pastel-blue to-blue-400" />
          <StatCard icon={Cpu}         label="CPU使用率"       value={`${sysInfo?.cpu_percent?.toFixed(1) ?? 0}%`}    color="bg-gradient-to-br from-pastel-pink to-pink-400" />
          <StatCard icon={MemoryStick} label="メモリ使用率"     value={`${sysInfo?.memory_percent?.toFixed(1) ?? 0}%`} sub={`${((sysInfo?.memory_used_mb ?? 0)/1024).toFixed(1)} / ${((sysInfo?.memory_total_mb ?? 0)/1024).toFixed(1)} GB`} color="bg-gradient-to-br from-pastel-purple to-purple-400" />
          <StatCard icon={HardDrive}   label="ディスク使用率"   value={`${sysInfo?.disk_percent?.toFixed(1) ?? 0}%`}  sub={`${sysInfo?.disk_used_gb?.toFixed(1) ?? 0} / ${sysInfo?.disk_total_gb?.toFixed(1) ?? 0} GB`} color="bg-gradient-to-br from-pastel-green to-green-400" />
        </div>

        {sysInfo && (
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white mb-4">システムリソース</h2>
            <div className="space-y-4">
              {[
                { label: 'CPU', value: sysInfo.cpu_percent },
                { label: 'メモリ', value: sysInfo.memory_percent },
                { label: 'ディスク', value: sysInfo.disk_percent },
              ].map(({ label, value }) => (
                <div key={label}>
                  <div className="flex justify-between text-sm font-semibold mb-1">
                    <span className="text-gray-600 dark:text-gray-300">{label}</span>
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
          <h2 className="font-black text-gray-800 dark:text-white mb-4">サーバー一覧</h2>
          {servers.length === 0 ? (
            <div className="text-center py-10 text-gray-400">
              <Server size={48} className="mx-auto mb-3 opacity-30" />
              <p className="font-semibold">サーバーがありません</p>
              <p className="text-sm mt-1">「サーバー管理」から追加してください</p>
            </div>
          ) : (
            <div className="space-y-2">
              {servers.map(s => (
                <div key={s.id} className="flex items-center justify-between p-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
                  <div className="flex items-center gap-3">
                    <span className={`status-dot ${s.status}`} />
                    <span className="font-bold text-gray-700 dark:text-white">{s.display_name || s.name}</span>
                    <span className="text-xs text-gray-400">:{s.port}</span>
                  </div>
                  <span className={`text-xs font-bold px-3 py-1 rounded-full ${s.status === 'running' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-500'}`}>
                    {s.status === 'running' ? '稼働中' : '停止中'}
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
