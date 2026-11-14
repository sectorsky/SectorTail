'use client'

/**
 * EN: Admin dashboard card displaying active user sessions with revocation and geographic inspection.
 * JA: アクティブなユーザーセッションの確認・強制終了および接続地域診断を提供する管理者用セッション管理カード。
 */

import { useCallback, useEffect, useState } from 'react'
import { MonitorSmartphone, RefreshCw, Trash2, Users } from 'lucide-react'
import toast from 'react-hot-toast'

import { useAppSettings } from '@/contexts/SettingsContext'
import { useI18n } from '@/contexts/I18nContext'
import { securityApi, userApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

interface AdminSessionInfo {
  jti: string
  user_id: string
  username: string
  display_name: string
  ip_address: string
  user_agent: string
  device_info: string
  os_info: string
  browser_info: string
  geo_region: string
  created_at?: string | null
  last_seen_at?: string | null
  expires_at?: string | null
  current: boolean
}

interface UserOption {
  id: string
  username: string
  display_name: string
}

const selectCls =
  'px-3 py-2 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border ' +
  'dark:bg-dream-surface dark:text-white text-sm font-semibold focus:outline-none'

export default function AdminSessionsCard() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [sessions, setSessions] = useState<AdminSessionInfo[]>([])
  const [users, setUsers] = useState<UserOption[]>([])
  const [userFilter, setUserFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [busyJti, setBusyJti] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await securityApi.listAllSessions(userFilter || undefined)
      setSessions(res.data)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('sessions.load_failed'), t))
    } finally {
      setLoading(false)
    }
  }, [userFilter, t])

  useEffect(() => { load() }, [load])

  // フィルタ用のユーザー一覧 (管理者のみ取得可能)
  useEffect(() => {
    let alive = true
    userApi.list().then((res) => {
      if (alive) setUsers(res.data as UserOption[])
    }).catch(() => {})
    return () => { alive = false }
  }, [])

  const revoke = async (s: AdminSessionInfo) => {
    if (busyJti) return
    if (!window.confirm(t('sessions.revoke_confirm'))) return
    setBusyJti(s.jti)
    try {
      await securityApi.revokeUserSession(s.user_id, s.jti)
      toast.success(t('sessions.revoked'))
      await load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('sessions.revoke_failed'), t))
    } finally {
      setBusyJti(null)
    }
  }

  /**
   * EN: Converts approximate geographic region code into localized display label.
   * JA: 概算地域コード（LAN / ループバック / 不明）をローカライズされた表示ラベルへ変換する。
   */
  const regionLabel = (code: string) => {
    if (!code) return t('sessions.region_unknown')
    if (code === 'LAN') return t('sessions.region_lan')
    if (code === 'LOOPBACK') return t('sessions.region_loopback')
    return code
  }

  return (
    <div className="card-puffy p-5">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Users size={18} className="text-pastel-pink" />
          <h3 className="font-black text-gray-800 dark:text-white">{t('sessions.admin_title')}</h3>
        </div>
        <button
          onClick={load}
          className="rounded-xl border border-pastel-blue/30 bg-white p-2 shadow-sm dark:bg-dream-surface"
          title={t('common.refresh')}
        >
          <RefreshCw size={14} className={`text-gray-500 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>
      <p className="mb-4 text-xs text-gray-500 dark:text-gray-400">{t('sessions.admin_desc')}</p>

      {/* EN: Per-user session filter dropdown. JA: ユーザー単位でのセッション絞り込みフィルタ。 */}
      <div className="mb-3">
        <select value={userFilter} onChange={(e) => setUserFilter(e.target.value)} className={selectCls}>
          <option value="">{t('sessions.filter_all_users')}</option>
          {users.map((u) => (
            <option key={u.id} value={u.id}>
              {u.display_name || u.username} (@{u.username})
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <div className="py-8 text-center text-gray-400">{t('common.loading')}</div>
      ) : sessions.length === 0 ? (
        <div className="py-8 text-center text-gray-400">{t('sessions.empty')}</div>
      ) : (
        <div className="space-y-2">
          {sessions.map((s) => (
            <div
              key={s.jti}
              className="flex items-center gap-3 rounded-2xl bg-pastel-blue/10 p-3 dark:bg-dream-surface"
            >
              <MonitorSmartphone size={18} className="flex-shrink-0 text-gray-400" />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  {/* ユーザー名は長くなりうるためバッジ行から切り離し、
                      横スクロール可能な領域とする。バッジ (「この端末」) には
                      flex-shrink-0 を付与して縦長表示を防止する。 */}
                  <span className="overflow-x-auto whitespace-nowrap text-sm font-bold text-gray-700 dark:text-white">
                    {s.display_name || s.username} (@{s.username})
                  </span>
                  {s.current && (
                    <span className="flex-shrink-0 rounded-full bg-green-100 px-2 py-0.5 text-[10px] font-black text-green-600 dark:bg-green-900/30 dark:text-green-300">
                      {t('sessions.current_badge')}
                    </span>
                  )}
                </div>
                {/* EN: Device, OS, and browser metadata displayed on its own scrollable row to avoid wrapping congestion.
                    JA: User-Agent 由来の端末・OS・ブラウザ情報を横スクロール可能な独立行として表示する。 */}
                <div className="mt-0.5 overflow-x-auto whitespace-nowrap text-[11px] text-gray-400">
                  {[s.device_info, s.os_info, s.browser_info].filter(Boolean).join(' / ') || s.user_agent || t('common.unknown')}
                </div>
                <div className="mt-0.5 flex flex-wrap gap-x-3 text-[11px] text-gray-400">
                  <span>{s.ip_address || '-'}</span>
                  <span>{regionLabel(s.geo_region)}</span>
                </div>
                <div className="mt-0.5 flex flex-wrap gap-x-3 text-[11px] text-gray-400">
                  {s.created_at && (
                    <span>{t('sessions.login_time_label')}: {formatDateTZ(s.created_at)}</span>
                  )}
                  {s.last_seen_at && (
                    <span>{t('sessions.last_seen_label')}: {formatDateTZ(s.last_seen_at)}</span>
                  )}
                </div>
              </div>
              <button
                onClick={() => revoke(s)}
                disabled={busyJti === s.jti}
                className="flex flex-shrink-0 items-center gap-1 rounded-xl border border-red-200 px-3 py-1.5 text-xs font-bold text-red-500 hover:bg-red-50 disabled:opacity-50 dark:border-red-900/40 dark:hover:bg-red-900/20"
              >
                <Trash2 size={12} />
                {t('sessions.revoke_btn')}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
