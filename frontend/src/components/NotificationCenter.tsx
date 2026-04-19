'use client'
import { useState, useEffect, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Bell, X, CheckCircle2, Loader2, AlertCircle, ChevronDown, ChevronUp, ExternalLink, Download, Play, Archive, Server, Calendar } from 'lucide-react'
import Link from 'next/link'

import { notificationApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'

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
  const [notifications, setNotifications] = useState<NotificationItem[]>([])

  const poll = useCallback(async () => {
    try {
      const res = await notificationApi.list({ limit: 50 })
      setNotifications(res.data)
    } catch {}
  }, [])

  useEffect(() => {
    poll()
    const timer = setInterval(poll, 3000)
    return () => clearInterval(timer)
  }, [poll])

  return { notifications, runningCount: notifications.filter((n) => n.status === 'running').length }
}

function ProgressBar({ progress, status }: { progress: number; status: string }) {
  const color =
    status === 'success' ? 'from-green-300 to-green-400' :
    status === 'failed' ? 'from-red-300 to-red-400' :
    'from-pastel-blue to-pastel-pink'

  return (
    <div className="relative h-2 w-full overflow-hidden rounded-full bg-gray-100 dark:bg-dream-bg">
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

  const running = notifications.filter((n) => n.status === 'running').length

  const grouped = notifications.reduce((acc, notif) => {
    const key = notif.group_id || notif.id
    if (!acc[key]) acc[key] = []
    acc[key].push(notif)
    return acc
  }, {} as Record<string, NotificationItem[]>)

  const toggleGroup = (groupId: string) => {
    setExpandedGroups((prev) => {
      const next = new Set(prev)
      if (next.has(groupId)) next.delete(groupId)
      else next.add(groupId)
      return next
    })
  }

  const toggleDetail = (id: string) => {
    setExpandedDetails((prev) => {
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
          className="fixed inset-0 z-50 flex items-start justify-end bg-black/30 p-4 pt-[64px] backdrop-blur-sm"
          onClick={(e) => e.target === e.currentTarget && onClose()}
        >
          <motion.div
            initial={{ y: -20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={{ y: -20, opacity: 0 }}
            transition={{ type: 'spring', damping: 28, stiffness: 320 }}
            className="card-puffy flex max-h-[85vh] w-full max-w-md flex-col overflow-hidden"
          >
            <div className="flex items-center justify-between border-b border-pastel-blue/20 px-5 py-4 dark:border-dream-border">
              <div className="flex items-center gap-2">
                <Bell size={17} className={running > 0 ? 'animate-pulse text-blue-400' : 'text-gray-400'} />
                <h3 className="font-black text-gray-800 dark:text-white">{t('notifications.title')}</h3>
                {running > 0 && <span className="rounded-full bg-blue-100 px-2 py-0.5 text-xs font-black text-blue-600">{running}</span>}
              </div>
              <div className="flex items-center gap-1">
                <button onClick={() => setCollapsed((v) => !v)} className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg">
                  {collapsed ? <ChevronDown size={15} /> : <ChevronUp size={15} />}
                </button>
                <button onClick={onClose} className="rounded-xl p-1.5 text-gray-400 hover:bg-gray-100 dark:hover:bg-dream-bg">
                  <X size={15} />
                </button>
              </div>
            </div>

            <AnimatePresence initial={false}>
              {!collapsed && (
                <motion.div key="body" initial={{ height: 0 }} animate={{ height: 'auto' }} exit={{ height: 0 }} className="flex flex-1 flex-col overflow-hidden">
                  <div className="flex-1 space-y-3 overflow-y-auto px-4 py-3">
                    {Object.keys(grouped).length === 0 ? (
                      <div className="py-8 text-center text-gray-400">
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
                            <div className="flex cursor-pointer items-center justify-between rounded-lg px-2 py-1 hover:bg-gray-50 dark:hover:bg-dream-bg" onClick={() => toggleGroup(groupId)}>
                              <span className="text-xs font-bold text-gray-500">{items[0].title} ({items.length})</span>
                              {isExpanded ? <ChevronUp size={14} className="text-gray-400" /> : <ChevronDown size={14} className="text-gray-400" />}
                            </div>
                          )}
                          {displayItems.map((notif) => {
                            const detailExpanded = expandedDetails.has(notif.id)
                            return (
                              <motion.div
                                key={notif.id}
                                layout
                                initial={{ opacity: 0, y: 6 }}
                                animate={{ opacity: 1, y: 0 }}
                                className={`space-y-2 rounded-2xl border p-3 ${
                                  notif.status === 'failed' ? 'border-red-200 bg-red-50 dark:border-red-900/30 dark:bg-red-900/10' :
                                  notif.status === 'success' ? 'border-green-200 bg-green-50 dark:border-green-900/30 dark:bg-green-900/10' :
                                  'border-pastel-blue/20 bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg'
                                }`}
                              >
                                <div className="flex cursor-pointer items-center justify-between gap-2" onClick={() => toggleDetail(notif.id)}>
                                  <div className="flex min-w-0 items-center gap-2">
                                    {getIcon(notif.type)}
                                    {notif.status === 'running' && <Loader2 size={13} className="shrink-0 animate-spin text-blue-400" />}
                                    {notif.status === 'success' && <CheckCircle2 size={13} className="shrink-0 text-green-500" />}
                                    {notif.status === 'failed' && <AlertCircle size={13} className="shrink-0 text-red-500" />}
                                    <span className="truncate text-sm font-bold text-gray-700 dark:text-white">{notif.title}</span>
                                  </div>
                                  <span className="shrink-0 text-xs font-black text-gray-500">{notif.progress}%</span>
                                </div>

                                <ProgressBar progress={notif.progress} status={notif.status} />

                                {notif.message && <p className="break-all text-xs text-gray-500 dark:text-gray-400">{notif.message}</p>}

                                {detailExpanded && notif.detail && notif.detail !== '{}' && (
                                  <div className="mt-2 rounded-xl bg-white/50 p-2 text-xs font-mono text-gray-600 break-all whitespace-pre-wrap dark:bg-black/20 dark:text-gray-300">
                                    {notif.detail}
                                  </div>
                                )}

                                {detailExpanded && notif.status === 'failed' && (
                                  <div className="mt-2 flex gap-2">
                                    <button className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-gray-600 shadow-sm hover:bg-gray-50 dark:bg-gray-800 dark:text-gray-300">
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

                  <div className="border-t border-pastel-blue/20 bg-gray-50 p-3 dark:border-dream-border dark:bg-dream-bg">
                    <Link href="/notifications" onClick={onClose} className="btn-puffy flex w-full items-center justify-center gap-2 py-2.5 text-sm font-bold text-gray-700">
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
