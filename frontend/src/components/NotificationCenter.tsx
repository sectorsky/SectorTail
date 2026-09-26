'use client'
/**
 * 通知センター。
 *
 * 修正 (今回 — 不具合 ⑤):
 *   - `useNotificationPoller` のポーリング間隔を 3000ms → 1500ms へ短縮し、
 *     バックエンドが頻繁に sub_progress を更新しても UI 反映が遅延しにくくする。
 *     さらに「実行中タスクがある時だけ短くする」アダプティブ方式とし、
 *     アイドル時 (実行中なし) は 5000ms に伸ばすことで全体負荷を抑える。
 *   - 過剰更新でブラウザが重くならないよう、結果が前回と同一の場合は
 *     state 更新そのものをスキップする (= 不要な再レンダ抑止)。
 *
 * 過去の修正 (維持):
 *   - 不具合②③: cancel 系 i18n / cancelling 状態 UX。
 *   - 不具合⑨: `i18n:<key>?param=value&...` 形式の翻訳。
 *   - 不具合⑧: 実行中バックアップに「キャンセル」ボタン。
 */
import { useEffect, useState, useCallback, useMemo, useSyncExternalStore } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useRouter, usePathname } from 'next/navigation'
import {
  Bell, X, CheckCircle2, Loader2, AlertCircle, Ban, ChevronDown, ChevronUp,
  ExternalLink, Download, Play, Archive, Server, Calendar, ShieldAlert, FolderUp
} from 'lucide-react'
import Link from 'next/link'
import toast from 'react-hot-toast'

import { backupApi } from '@/lib/api'
import {
  startNotificationPolling, subscribeNotifications,
  getNotificationsSnapshot, EMPTY_NOTIFICATIONS,
} from '@/lib/notificationStore'
import { useI18n } from '@/contexts/I18nContext'

export interface NotificationItem {
  id: string
  type: string
  status: 'running' | 'success' | 'failed' | 'cancelling' | 'cancelled'
  title: string
  message: string
  detail: string
  group_id: string
  progress: number
  created_at: string
  server_id?: string | null
}

interface SubProgressShape {
  sub_progress?: number
  sub_label_key?: string
  sub_label_params?: Record<string, string | number>
  sub_eta_seconds?: number
  task_index?: number
  task_total?: number
}

function parseDetail(raw: string): { sub: SubProgressShape; rest: any } {
  if (!raw || raw === '{}') return { sub: {}, rest: {} }
  try {
    const data = JSON.parse(raw)
    if (typeof data !== 'object' || data === null) return { sub: {}, rest: {} }
    const sub: SubProgressShape = {}
    const rest: any = {}
    for (const k of Object.keys(data)) {
      if (
        k === 'sub_progress' || k === 'sub_label_key' || k === 'sub_label_params' ||
        k === 'sub_eta_seconds' || k === 'task_index' || k === 'task_total'
      ) {
        ;(sub as any)[k] = data[k]
      } else {
        rest[k] = data[k]
      }
    }
    return { sub, rest }
  } catch {
    return { sub: {}, rest: {} }
  }
}

function formatEta(seconds: number | undefined, t: (k: string, p?: any) => string): string {
  if (seconds == null || !Number.isFinite(seconds)) return ''
  const s = Math.max(0, Math.floor(seconds))
  if (s <= 0) return t('notifications.eta_zero')
  if (s < 60) return t('notifications.eta_seconds', { seconds: s })
  const m = Math.floor(s / 60)
  const rs = s % 60
  if (m < 60) return t('notifications.eta_minutes', { minutes: m, seconds: rs })
  const h = Math.floor(m / 60)
  const rm = m % 60
  return t('notifications.eta_hours', { hours: h, minutes: rm })
}

/**
 * 不具合⑤: 通知ポーラー。
 *   - 実行中タスクがあるとき: 1500ms 間隔で更新 (UI 反映を体感的に滑らかに)
 *   - アイドル時:           5000ms 間隔 (全体負荷削減)
 *   - 同一スナップショットなら setState を呼ばず再レンダリング抑制
 */
/**
 * [F-105] 通知ポーラー (共有ストア方式)。
 * 実体は @/lib/notificationStore のシングルトンで、Header / Sidebar の
 * 双方が同じポーリング結果を購読する (旧実装の 2 系統並走ポーリングを廃止)。
 * 401 受信時は即座に停止し、連続失敗時は指数バックオフで再試行する。
 */
export function useNotificationPoller() {
  const notifications = useSyncExternalStore(
    subscribeNotifications,
    getNotificationsSnapshot,
    () => EMPTY_NOTIFICATIONS,
  )
  useEffect(() => { startNotificationPolling() }, [])
  return {
    notifications,
    runningCount: notifications.filter(
      (n) => n.status === 'running' || n.status === 'cancelling',
    ).length,
  }
}

function ProgressBar({
  progress, status, variant = 'main',
}: { progress: number; status: string; variant?: 'main' | 'sub' }) {
  const color =
    status === 'success' ? 'from-green-300 to-green-400' :
    status === 'failed' ? 'from-red-300 to-red-400' :
    status === 'cancelled' ? 'from-gray-300 to-gray-400' :
    status === 'cancelling' ? 'from-amber-300 to-amber-400' :
    variant === 'sub' ? 'from-pastel-pink to-pastel-blue' :
    'from-pastel-blue to-pastel-pink'

  const heightClass = variant === 'sub' ? 'h-1.5' : 'h-2'

  return (
    <div className={`relative ${heightClass} w-full overflow-hidden rounded-full bg-gray-100 dark:bg-dream-bg`}>
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${Math.max(0, Math.min(100, progress))}%` }}
        transition={{ duration: 0.25, ease: 'easeOut' }}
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
  const router = useRouter()
  const pathname = usePathname()
  const [collapsed, setCollapsed] = useState(false)
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set())
  const [expandedDetails, setExpandedDetails] = useState<Set<string>>(new Set())
  const [cancellingIds, setCancellingIds] = useState<Set<string>>(new Set())

  const running = useMemo(
    () => notifications.filter((n) => n.status === 'running' || n.status === 'cancelling').length,
    [notifications],
  )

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
      case 'file': return <Download size={14} className="text-indigo-500" />
      // [今回追加] セキュリティ通知 (権限変更 / 高危険操作 / 期限付き権限の失効)
      case 'security': return <ShieldAlert size={14} className="text-amber-500" />
      // [TSK-03/TSK-04] サーバーインポート (ZIP / フォルダ) タスクのアイコン。
      case 'import': return <Archive size={14} className="text-teal-500" />
      default: return <Bell size={14} className="text-gray-500" />
    }
  }

  const translateNotifText = useCallback(
    (raw: string): string => {
      if (!raw) return ''
      if (!raw.startsWith('i18n:')) return raw
      const body = raw.slice('i18n:'.length)
      const qIndex = body.indexOf('?')
      const key = qIndex >= 0 ? body.slice(0, qIndex) : body
      const params: Record<string, string | number> = {}
      if (qIndex >= 0) {
        const qs = body.slice(qIndex + 1)
        try {
          const sp = new URLSearchParams(qs)
          sp.forEach((value, name) => {
            params[name] = value
          })
        } catch {
          /* noop */
        }
      }
      const LEGACY_OTHER = new Set(['その他', 'Other', 'Otros', '其他', '기타'])
      const isOtherKey = (v: any) => v === '__other__' || LEGACY_OTHER.has(String(v ?? ''))
      if (isOtherKey(params.profile_key) || isOtherKey(params.profile)) {
        params.profile = t('backup.other_profile')
      }
      const translated = t(key, params)
      return translated || key
    },
    [t],
  )

  const translateApiDetail = useCallback(
    (raw: any, fallbackKey: string): string => {
      if (raw == null) return t(fallbackKey)
      let s = ''
      if (typeof raw === 'string') s = raw
      else if (typeof raw === 'object' && typeof (raw as any).detail === 'string') s = (raw as any).detail
      else {
        try { s = JSON.stringify(raw) } catch { s = String(raw) }
      }
      if (s.startsWith('i18n:')) return translateNotifText(s)
      return s || t(fallbackKey)
    },
    [t, translateNotifText],
  )

  const handleCancel = async (notif: NotificationItem) => {
    if (notif.type !== 'backup' && notif.type !== 'restore') return
    if (!notif.server_id) {
      toast.error(t('notifications.cancel_failed_no_server'))
      return
    }
    if (cancellingIds.has(notif.id)) return
    setCancellingIds((prev) => {
      const n = new Set(prev)
      n.add(notif.id)
      return n
    })
    try {
      await backupApi.cancelJob(notif.server_id, notif.id)
      toast.success(t('notifications.cancel_requested'))
    } catch (exc: any) {
      const detail = exc?.response?.data?.detail
      toast.error(translateApiDetail(detail, 'notifications.cancel_failed'))
    } finally {
      setCancellingIds((prev) => {
        const n = new Set(prev)
        n.delete(notif.id)
        return n
      })
    }
  }

  const statusBadgeLabel = (status: string): string => {
    switch (status) {
      case 'running': return t('notifications.status_running')
      case 'success': return t('notifications.status_success')
      case 'failed': return t('notifications.status_failed')
      case 'cancelling': return t('notifications.status_cancelling')
      case 'cancelled': return t('notifications.status_cancelled')
      default: return status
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
                              <span className="text-xs font-bold text-gray-500">{translateNotifText(items[0].title)} ({items.length})</span>
                              {isExpanded ? <ChevronUp size={14} className="text-gray-400" /> : <ChevronDown size={14} className="text-gray-400" />}
                            </div>
                          )}
                          {displayItems.map((notif) => {
                            const detailExpanded = expandedDetails.has(notif.id)
                            const isCancellable =
                              (notif.status === 'running' || notif.status === 'cancelling')
                              && (notif.type === 'backup' || notif.type === 'restore')
                              && !!notif.server_id
                            const { sub, rest } = parseDetail(notif.detail || '')
                            const showSub =
                              (notif.status === 'running' || notif.status === 'cancelling')
                              && typeof sub.sub_progress === 'number'
                            const subLabelText = sub.sub_label_key
                              ? (t(sub.sub_label_key, sub.sub_label_params || {}) || sub.sub_label_key)
                              : ''
                            const taskN = sub.task_index
                            const taskM = sub.task_total
                            const showTaskCount = typeof taskN === 'number' && typeof taskM === 'number' && taskM > 0
                            const etaText = ((notif.status === 'running' || notif.status === 'cancelling') && typeof sub.sub_eta_seconds === 'number')
                              ? formatEta(sub.sub_eta_seconds, t)
                              : ''

                            return (
                              <motion.div
                                key={notif.id}
                                layout
                                initial={{ opacity: 0, y: 6 }}
                                animate={{ opacity: 1, y: 0 }}
                                className={`space-y-2 rounded-2xl border p-3 ${
                                  notif.status === 'failed' ? 'border-red-200 bg-red-50 dark:border-red-900/30 dark:bg-red-900/10' :
                                  notif.status === 'success' ? 'border-green-200 bg-green-50 dark:border-green-900/30 dark:bg-green-900/10' :
                                  notif.status === 'cancelled' ? 'border-gray-200 bg-gray-50 dark:border-gray-700/30 dark:bg-gray-700/20' :
                                  notif.status === 'cancelling' ? 'border-amber-200 bg-amber-50 dark:border-amber-900/30 dark:bg-amber-900/10' :
                                  'border-pastel-blue/20 bg-pastel-blue/10 dark:border-dream-border dark:bg-dream-bg'
                                }`}
                              >
                                <div className="flex cursor-pointer items-center justify-between gap-2" onClick={() => toggleDetail(notif.id)}>
                                  <div className="flex min-w-0 items-center gap-2">
                                    {getIcon(notif.type)}
                                    {notif.status === 'running' && <Loader2 size={13} className="shrink-0 animate-spin text-blue-400" />}
                                    {notif.status === 'cancelling' && <Loader2 size={13} className="shrink-0 animate-spin text-amber-500" />}
                                    {notif.status === 'success' && <CheckCircle2 size={13} className="shrink-0 text-green-500" />}
                                    {notif.status === 'failed' && <AlertCircle size={13} className="shrink-0 text-red-500" />}
                                    {notif.status === 'cancelled' && <Ban size={13} className="shrink-0 text-gray-400" />}
                                    <span className="truncate text-sm font-bold text-gray-700 dark:text-white">{translateNotifText(notif.title)}</span>
                                  </div>
                                  <div className="shrink-0 flex items-center gap-2">
                                    <span className="rounded-full bg-white/70 px-2 py-0.5 text-[10px] font-black uppercase text-gray-500 dark:bg-dream-surface dark:text-gray-300">
                                      {statusBadgeLabel(notif.status)}
                                    </span>
                                    <span className="text-xs font-black text-gray-500">{notif.progress}%</span>
                                  </div>
                                </div>

                                <div className="space-y-1">
                                  <div className="flex items-center justify-between text-[10px] font-bold text-gray-500 dark:text-gray-300">
                                    <span>
                                      {t('notifications.overall_progress')}
                                      {showTaskCount && (
                                        <> · {t('notifications.task_count', { current: taskN, total: taskM })}</>
                                      )}
                                    </span>
                                  </div>
                                  <ProgressBar progress={notif.progress} status={notif.status} variant="main" />
                                </div>

                                {showSub && (
                                  <div className="space-y-1">
                                    <div className="flex items-center justify-between text-[10px] font-bold text-pink-500/80 dark:text-pink-300/80">
                                      <span className="truncate">
                                        {subLabelText || t('notifications.current_task')}
                                      </span>
                                      <span className="shrink-0 ml-2 flex items-center gap-2">
                                        {etaText && <span className="text-gray-400">{t('notifications.eta_label')}: {etaText}</span>}
                                        <span>{Math.max(0, Math.min(100, sub.sub_progress || 0))}%</span>
                                      </span>
                                    </div>
                                    <ProgressBar progress={sub.sub_progress || 0} status={notif.status} variant="sub" />
                                  </div>
                                )}

                                {notif.message && (
                                  <p className="break-all text-xs text-gray-500 dark:text-gray-400">
                                    {translateNotifText(notif.message)}
                                  </p>
                                )}

                                {/* [インポート刷新 Part 06] type='import' の表示強化 (REQ-022):
                                    完了時はサーバー名+確定ポートを表示し、警告/変更 (サニタイズ)
                                    件数はクリックで詳細 JSON を開く。他 type の表示は変更しない。 */}
                                {notif.type === 'import' && notif.status === 'success' && (rest.server_name || rest.port != null) && (
                                  <p className="text-xs font-bold text-teal-600 dark:text-teal-300">
                                    {t('import.notif_summary', { name: String(rest.server_name || ''), port: Number(rest.port || 0) })}
                                  </p>
                                )}
                                {notif.type === 'import' && ((Number(rest.warnings_count) || 0) > 0 || (Number(rest.sanitized_count) || 0) > 0) && (
                                  <button type="button" onClick={(ev) => { ev.stopPropagation(); toggleDetail(notif.id) }}
                                    className="text-left text-[11px] font-bold text-amber-600 underline decoration-dotted dark:text-amber-300">
                                    {t('import.notif_warnings', { warnings: Number(rest.warnings_count) || 0, sanitized: Number(rest.sanitized_count) || 0 })}
                                  </button>
                                )}
                                {notif.type === 'import' && notif.status === 'success' && notif.server_id && (
                                  <Link href={`/servers/${notif.server_id}`} onClick={(ev) => { ev.stopPropagation(); onClose() }}
                                    className="inline-flex items-center gap-1 text-[11px] font-bold text-blue-500 hover:underline">
                                    <ExternalLink size={11} /> {t('import.notif_open_server')}
                                  </Link>
                                )}

                                {detailExpanded && rest && Object.keys(rest).length > 0 && (
                                  <div className="mt-2 rounded-xl bg-white/50 p-2 text-xs font-mono text-gray-600 break-all whitespace-pre-wrap dark:bg-black/20 dark:text-gray-300">
                                    {JSON.stringify(rest, null, 2)}
                                  </div>
                                )}

                                {isCancellable && (
                                  <div className="flex gap-2 pt-1">
                                    <button
                                      type="button"
                                      onClick={(ev) => { ev.stopPropagation(); handleCancel(notif) }}
                                      disabled={cancellingIds.has(notif.id) || notif.status === 'cancelling'}
                                      className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-amber-600 shadow-sm hover:bg-amber-50 disabled:opacity-40 dark:bg-gray-800 dark:text-amber-300"
                                    >
                                      <Ban size={12} />{' '}
                                      {notif.status === 'cancelling'
                                        ? t('notifications.status_cancelling')
                                        : t('notifications.cancel')}
                                    </button>
                                  </div>
                                )}

                                {notif.type === 'import' && (notif.status === 'running' || notif.status === 'cancelling') && (
                                  <div className="flex gap-2 pt-1">
                                    <button
                                      type="button"
                                      onClick={(ev) => {
                                        ev.stopPropagation()
                                        router.push('/servers?openImport=1')
                                        onClose()
                                      }}
                                      className="flex items-center gap-1 rounded-lg bg-white px-3 py-1.5 text-xs font-bold text-blue-600 shadow-sm hover:bg-blue-50 dark:bg-gray-800 dark:text-blue-300"
                                    >
                                      <FolderUp size={12} /> {t('import.btn', { defaultValue: 'インポート画面を開く' })}
                                    </button>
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
