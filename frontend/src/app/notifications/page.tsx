'use client'
import { useEffect, useState, useCallback } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { notificationApi, serverApi } from '@/lib/api'
import { NotificationItem } from '@/components/NotificationCenter'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { Download, Search, Filter, Bell, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react'
import { motion } from 'framer-motion'
import toast from 'react-hot-toast'

export default function NotificationsPage() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const[notifications, setNotifications] = useState<NotificationItem[]>([])
  const [servers, setServers] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const[hasMore, setHasMore] = useState(true)
  
  const [filters, setFilters] = useState({
    type: '',
    status: '',
    server_id: '',
    keyword: ''
  })

  const loadServers = useCallback(async () => {
    try {
      const res = await serverApi.list()
      setServers(res.data)
    } catch {}
  },[])

  const loadNotifications = useCallback(async (isLoadMore = false) => {
    if (isLoadMore) setLoadingMore(true)
    else setLoading(true)
    
    try {
      const offset = isLoadMore ? notifications.length : 0
      const res = await notificationApi.list({ ...filters, limit: 50, offset })
      
      if (isLoadMore) {
        setNotifications(prev => [...prev, ...res.data])
      } else {
        setNotifications(res.data)
      }
      setHasMore(res.data.length === 50)
    } catch {
      toast.error(t('common.error'))
    } finally {
      setLoading(false)
      setLoadingMore(false)
    }
  }, [filters, notifications.length, t])

  useEffect(() => {
    loadServers()
  }, [loadServers])

  useEffect(() => {
    loadNotifications(false)
  },[filters])

  const handleExport = async () => {
    try {
      const res = await notificationApi.export(filters)
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', 'notifications.csv')
      document.body.appendChild(link)
      link.click()
      link.remove()
    } catch {
      toast.error(t('common.error'))
    }
  }

  const getIcon = (status: string) => {
    switch (status) {
      case 'running': return <Loader2 size={16} className="animate-spin text-blue-400" />
      case 'success': return <CheckCircle2 size={16} className="text-green-500" />
      case 'failed':  return <AlertCircle size={16} className="text-red-500" />
      default: return <Bell size={16} className="text-gray-400" />
    }
  }

  return (
    <AppLayout title={t('nav.notifications')}>
      <div className="space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <div className="flex items-center gap-3">
            <Bell size={20} className="text-pastel-pink" />
            <h2 className="font-black text-gray-800 dark:text-white text-xl">{t('nav.notifications')}</h2>
          </div>
          <button onClick={handleExport} className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm flex items-center gap-2">
            <Download size={16} /> {t('common.export')} CSV
          </button>
        </div>

        <div className="card-puffy p-4 flex flex-wrap gap-3">
          <div className="flex-1 min-w-[200px] relative">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input 
              value={filters.keyword} 
              onChange={e => setFilters(f => ({ ...f, keyword: e.target.value }))}
              placeholder={t('common.search')}
              className="w-full pl-9 pr-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none"
            />
          </div>
          <select value={filters.type} onChange={e => setFilters(f => ({ ...f, type: e.target.value }))} className="px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none">
            <option value="">{t('notifications.filter_all_types')}</option>
            <option value="backup">Backup</option>
            <option value="restore">Restore</option>
            <option value="schedule">Schedule</option>
            <option value="server">Server</option>
          </select>
          <select value={filters.status} onChange={e => setFilters(f => ({ ...f, status: e.target.value }))} className="px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none">
            <option value="">{t('notifications.filter_all_status')}</option>
            <option value="running">Running</option>
            <option value="success">Success</option>
            <option value="failed">Failed</option>
          </select>
          <select value={filters.server_id} onChange={e => setFilters(f => ({ ...f, server_id: e.target.value }))} className="px-4 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none">
            <option value="">{t('notifications.filter_all_servers')}</option>
            {servers.map(s => <option key={s.id} value={s.id}>{s.display_name || s.name}</option>)}
          </select>
        </div>

        <div className="card-puffy p-4">
          {loading ? (
            <div className="text-center py-10 text-gray-400">{t('common.loading')}</div>
          ) : notifications.length === 0 ? (
            <div className="text-center py-10 text-gray-400">
              <Bell size={40} className="mx-auto mb-2 opacity-30" />
              <p>{t('notifications.empty')}</p>
            </div>
          ) : (
            <div className="space-y-2">
              {notifications.map(n => (
                <motion.div key={n.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex items-start gap-3 p-4 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
                  <div className="mt-1">{getIcon(n.status)}</div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <h4 className="font-bold text-gray-800 dark:text-white truncate">{n.title}</h4>
                      <span className="text-xs text-gray-400 whitespace-nowrap">{formatDateTZ(n.created_at)}</span>
                    </div>
                    <p className="text-sm text-gray-600 dark:text-gray-300 mt-1">{n.message}</p>
                    {n.detail && n.detail !== "{}" && (
                      <div className="mt-2 p-2 bg-white/50 dark:bg-black/20 rounded-xl text-xs font-mono text-gray-500 overflow-x-auto">
                        {n.detail}
                      </div>
                    )}
                  </div>
                </motion.div>
              ))}
              {hasMore && (
                <button onClick={() => loadNotifications(true)} disabled={loadingMore} className="w-full py-3 mt-4 rounded-xl border-2 border-pastel-blue/30 text-gray-500 font-bold hover:bg-pastel-blue/10 transition-colors">
                  {loadingMore ? t('common.loading') : t('notifications.load_more')}
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
