'use client'
import { useState, useEffect, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Bell, X, CheckCircle2, Loader2, AlertCircle, ChevronDown, ChevronUp, ExternalLink, Download, Play, Archive, Server, Calendar } from 'lucide-react'
import { notificationApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import Link from 'next/link'

export interface NotificationItem {
  id: string
  type: string
  status: 'running' | 'success' | 'failed'
  title: string
  message: string
  detail: string
  group_id: string
  progress: number
  created_at: string
}

export function useNotificationPoller() {
  const[notifications, setNotifications] = useState<NotificationItem[]>([])

  const poll = useCallback(async () => {
    try {
      const res = await notificationApi.list({ limit: 50 })
      setNotifications(res.data)
    } catch {}
  },[])

  useEffect(() => {
    poll()
    const timer = setInterval(poll, 3000)
    return () => clearInterval(timer)
  }, [poll])

  return { notifications, runningCount: notifications.filter(n => n.status === 'running').length }
}

function ProgressBar({ progress, status }: { progress: number; status: string }) {
  const color =
    status === 'success' ? 'from-green-300 to-green-400' :
    status === 'failed'  ? 'from-red-300 to-red-400' :
    'from-pastel-blue to-pastel-pink'
  return (
    <div className="relative w-full h-2 bg-gray-100 dark:bg-dream-bg rounded-full overflow-hidden">
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${progress}%` }}
        transition={{ duration: 0.35, ease: 'easeOut' }}
        className={`h-full rounded-full bg-gradient-to-r ${color}`}
      />
    </div>
  )
}

interface Props {
  open: boolean
  onClose: () => void
  notifications: NotificationItem[]
}

export function NotificationCenter({ open, onClose, notifications }: Props) {
  const { t } = useI18n()
  const [collapsed, setCollapsed] = useState(false)
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set())
  const [expandedDetails, setExpandedDetails] = useState<Set<string>>(new Set())

  const running = notifications.filter(n => n.status === 'running').length

  const grouped = notifications.reduce((acc, notif) => {
    const key = notif.group_id || notif.id
    if (!acc[key]) acc[key] =[]
    acc[key].push(notif)
    return acc
  }, {} as Record<string, NotificationItem[]>)

  const toggleGroup = (groupId: string) => {
    setExpandedGroups(prev => {
      const next = new Set(prev)
      if (next.has(groupId)) next.delete(groupId)
      else next.add(groupId)
      return next
    })
  }

  const toggleDetail = (id: string) => {
    setExpandedDetails(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const getIcon = (type: string) => {
    switch (type) {
      case 'backup': return <Archive size={14} className="text-purple-500" />
      case 'restore': return <Download size={14} className="text-blue-500" />
      case 'schedule': return <Calendar size={14} className="text-yellow-500" />
      case 'server': return <Server size={14} className="text-green-500" />
      default: return <Bell size={14} className="text-gray-500" />
    }
  }

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-start justify-end p-4 pt-[64px] bg-black/30 backdrop-blur-sm"
          onClick={e => e.target === e.currentTarget && onClose()}
        >
          <motion.div
            initial={{ y: -20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: -20, opacity: 0 }}
            transition={{ type: 'spring', damping: 28, stiffness: 320 }}
            className="card-puffy w-full max-w-md overflow-hidden flex flex-col max-h-[85vh]"
          >
            <div className="flex items-center justify-between px-5 py-4 border-b border-pastel-blue/20 dark:border-dream-border">
              <div className="flex items-center gap-2">
                <Bell size={17} className={running > 0 ? 'text-blue-400 animate-pulse' : 'text-gray-400'} />
                <h3 className="font-black text-gray-800 dark:text-white">{t('notifications.title')}</h3>
                {running > 0 && (
                  <span className="px-2 py-0.5 bg-blue-100 text-blue-600 rounded-full text-xs font-black">
                    {running}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-1">
                <button onClick={() => setCollapsed(v => !v)} className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400">
                  {collapsed ? <ChevronDown size={15} /> : <ChevronUp size={15} />}
                </button>
                <button onClick={onClose} className="p-1.5 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-bg text-gray-400">
                  <X size={15} />
                </button>
              </div>
            </div>

            <AnimatePresence initial={false}>
              {!collapsed && (
                <motion.div
                  key="body"
                  initial={{ height: 0 }}
                  animate={{ height: 'auto' }}
                  exit={{ height: 0 }}
                  className="overflow-hidden flex-1 flex flex-col"
                >
                  <div className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
                    {Object.keys(grouped).length === 0 ? (
                      <div className="text-center py-8 text-gray-400">
                        <CheckCircle2 size={28} className="mx-auto mb-2 opacity-30" />
                        <p className="text-sm font-semibold">{t('notifications.empty')}</p>
                      </div>
                    ) : Object.entries(grouped).map(([groupId, items]) => {
                      const isGroup = items.length > 1
                      const isExpanded = expandedGroups.has(groupId)
                      const displayItems = isGroup && !isExpanded ? [items[0]] : items

                      return (
                        <div key={groupId} className="space-y-2">
                          {isGroup && (
                            <div 
                              className="flex items-center justify-between px-2 py-1 cursor-pointer hover:bg-gray-50 dark:hover:bg-dream-bg rounded-lg"
                              onClick={() => toggleGroup(groupId)}
                            >
                              <span className="text-xs font-bold text-gray-500">{items[0].title} ({items.length})</span>
                              {isExpanded ? <ChevronUp size={14} className="text-gray-400" /> : <ChevronDown size={14} className="text-gray-400" />}
                            </div>
                          )}
                          {displayItems.map(notif => {
                            const detailExpanded = expandedDetails.has(notif.id)
                            return (
                              <motion.div
                                key={notif.id}
                                layout
                                initial={{ opacity: 0, y: 6 }}
                                animate={{ opacity: 1, y: 0 }}
                                className={`rounded-2xl p-3 space-y-2 border ${
                                  notif.status === 'failed' ? 'bg-red-50 border-red-200 dark:bg-red-900/10 dark:border-red-900/30' :
                                  notif.status === 'success' ? 'bg-green-50 border-green-200 dark:bg-green-900/10 dark:border-green-900/30' :
                                  'bg-pastel-blue/10 border-pastel-blue/20 dark:bg-dream-bg dark:border-dream-border'
                                }`}
                              >
                                <div className="flex items-center justify-between gap-2 cursor-pointer" onClick={() => toggleDetail(notif.id)}>
                                  <div className="flex items-center gap-2 min-w-0">
                                    {getIcon(notif.type)}
                                    {notif.status === 'running' && <Loader2 size={13} className="animate-spin text-blue-400 flex-shrink-0" />}
                                    {notif.status === 'success' && <CheckCircle2 size={13} className="text-green-500 flex-shrink-0" />}
                                    {notif.status === 'failed'  && <AlertCircle  size={13} className="text-red-500 flex-shrink-0" />}
                                    <span className="font-bold text-sm text-gray-700 dark:text-white truncate">{notif.title}</span>
                                  </div>
                                  <span className="text-xs font-black text-gray-500 flex-shrink-0">{notif.progress}%</span>
                                </div>

                                <ProgressBar progress={notif.progress} status={notif.status} />

                                {notif.message && (
                                  <p className="text-xs text-gray-500 dark:text-gray-400 truncate">{notif.message}</p>
                                )}

                                {detailExpanded && notif.detail && notif.detail !== "{}" && (
                                  <div className="mt-2 p-2 bg-white/50 dark:bg-black/20 rounded-xl text-xs font-mono text-gray-600 dark:text-gray-300 overflow-x-auto">
                                    {notif.detail}
                                  </div>
                                )}
                                
                                {detailExpanded && notif.status === 'failed' && (
                                  <div className="flex gap-2 mt-2">
                                    <button className="px-3 py-1.5 bg-white dark:bg-gray-800 rounded-lg text-xs font-bold text-gray-600 dark:text-gray-300 shadow-sm flex items-center gap-1 hover:bg-gray-50">
                                      <Play size={12} /> {t('common.retry')}
                                    </button>
                                  </div>
                                )}
                              </motion.div>
                            )
                          })}
                        </div>
                      )
                    })}
                  </div>
                  
                  <div className="p-3 border-t border-pastel-blue/20 dark:border-dream-border bg-gray-50 dark:bg-dream-bg">
                    <Link href="/notifications" onClick={onClose} className="w-full btn-puffy py-2.5 text-gray-700 font-bold text-sm flex items-center justify-center gap-2">
                      <ExternalLink size={16} /> {t('notifications.view_all')}
                    </Link>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
