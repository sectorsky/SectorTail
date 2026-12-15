'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Admin dashboard card displaying active user sessions with single and bulk revocation actions.
 * JA: アクティブなユーザーセッションの確認・個別終了・全セッション一括終了を提供する管理者用カード。
 */
import { useCallback, useEffect, useState } from 'react'
import { MonitorSmartphone, RefreshCw, ShieldOff, Trash2, Users } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useI18n } from '@/contexts/I18nContext'
import { securityApi, userApi } from '@/lib/api'
import { isReauthCancelled } from '@/lib/reauth'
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

const SELECT_CLS =
  'max-w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-2 text-sm font-semibold text-gray-700 focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white'

/**
 * EN: Displays cross-user sessions with per-user filter, modal revocation, and global session invalidation.
 * JA: 全ユーザーのログイン中セッションを一覧表示し、個別失効と全セッション一括失効を提供。
 */
export default function AdminSessionsCard() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [sessions, setSessions] = useState<AdminSessionInfo[]>([])
  const [users, setUsers] = useState<UserOption[]>([])
  const [userFilter, setUserFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [busyJti, setBusyJti] = useState<string | null>(null)
  const [revokeTarget, setRevokeTarget] = useState<AdminSessionInfo | null>(null)
  const [revokeAllOpen, setRevokeAllOpen] = useState(false)
  const [revokingAll, setRevokingAll] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await securityApi.listAllSessions(userFilter || undefined)
      setSessions(res.data)
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('sessions.load_failed'), t))
    } finally {
      setLoading(false)
    }
  }, [userFilter, t])

  useEffect(() => {
    void load()
  }, [load])

  useEffect(() => {
    let alive = true
    userApi
      .list()
      .then(res => {
        if (alive) setUsers(res.data as UserOption[])
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [])

  const executeRevokeSingle = async () => {
    if (!revokeTarget || busyJti) return
    const target = revokeTarget
    setBusyJti(target.jti)
    try {
      await securityApi.revokeUserSession(target.user_id, target.jti)
      toast.success(t('sessions.revoked'))
      setRevokeTarget(null)
      await load()
    } catch (e: unknown) {
      if (isReauthCancelled(e)) return
      toast.error(extractErrorMessage(e, t('sessions.revoke_failed'), t))
    } finally {
      setBusyJti(null)
    }
  }

  const executeRevokeAll = async () => {
    if (revokingAll) return
    setRevokingAll(true)
    try {
      const res = await securityApi.revokeAllSessions()
      const count = (res.data as { revoked?: number })?.revoked ?? 0
      toast.success(t('sessions.revoked_all_count', { count }))
      setRevokeAllOpen(false)
      await load()
    } catch (e: unknown) {
      if (isReauthCancelled(e)) return
      toast.error(extractErrorMessage(e, t('sessions.revoke_failed'), t))
    } finally {
      setRevokingAll(false)
    }
  }

  const regionLabel = (code: string) => {
    if (!code) return t('sessions.region_unknown')
    if (code === 'LAN') return t('sessions.region_lan')
    if (code === 'LOOPBACK') return t('sessions.region_loopback')
    return code
  }

  const nonCurrentCount = sessions.filter(s => !s.current).length

  return (
    <div className="card-puffy p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Users size={18} className="text-pastel-pink" />
          <h3 className="font-black text-gray-800 dark:text-white">{t('sessions.admin_title')}</h3>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void load()}
            className="rounded-xl border border-pastel-blue/30 bg-white p-2 shadow-sm dark:border-dream-border dark:bg-dream-surface"
            title={t('common.refresh')}
            aria-label={t('common.refresh')}
          >
            <RefreshCw size={14} className={`text-gray-500 dark:text-gray-300 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button
            type="button"
            onClick={() => setRevokeAllOpen(true)}
            disabled={revokingAll || nonCurrentCount === 0}
            className="inline-flex items-center gap-1.5 rounded-xl border-2 border-red-200 px-3 py-1.5 text-xs font-bold text-red-500 hover:bg-red-50 disabled:opacity-50 dark:border-red-900/40 dark:text-red-300 dark:hover:bg-red-900/20"
          >
            <ShieldOff size={13} />
            {t('sessions.revoke_all_btn')}
          </button>
        </div>
      </div>

      <p className="mb-4 text-xs text-gray-500 dark:text-gray-400">{t('sessions.admin_desc')}</p>

      <div className="mb-3">
        <select value={userFilter} onChange={e => setUserFilter(e.target.value)} className={SELECT_CLS}>
          <option value="">{t('sessions.filter_all_users')}</option>
          {users.map(u => (
            <option key={u.id} value={u.id}>
              {u.display_name || u.username} (@{u.username})
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <LoadingSpinner className="py-8" />
      ) : sessions.length === 0 ? (
        <div className="py-8 text-center text-gray-400">{t('sessions.empty')}</div>
      ) : (
        <div className="space-y-2">
          {sessions.map(s => (
            <div key={s.jti} className="flex items-center gap-3 rounded-2xl bg-pastel-blue/10 p-3 dark:bg-dream-bg/60">
              <MonitorSmartphone size={18} className="flex-shrink-0 text-gray-400" />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="overflow-x-auto whitespace-nowrap text-sm font-bold text-gray-700 dark:text-white">
                    {s.display_name || s.username} (@{s.username})
                  </span>
                  {s.current && (
                    <span className="flex-shrink-0 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-black text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300">
                      {t('sessions.current_badge')}
                    </span>
                  )}
                </div>
                <div className="mt-0.5 overflow-x-auto whitespace-nowrap text-[11px] text-gray-400">
                  {[s.device_info, s.os_info, s.browser_info].filter(Boolean).join(' / ') || s.user_agent || t('common.unknown')}
                </div>
                <div className="mt-0.5 flex flex-wrap gap-x-3 text-[11px] text-gray-400">
                  <span>{s.ip_address || '-'}</span>
                  <span>{regionLabel(s.geo_region)}</span>
                </div>
                <div className="mt-0.5 flex flex-wrap gap-x-3 text-[11px] text-gray-400">
                  {s.created_at && <span>{t('sessions.login_time_label')}: {formatDateTZ(s.created_at)}</span>}
                  {s.last_seen_at && <span>{t('sessions.last_seen_label')}: {formatDateTZ(s.last_seen_at)}</span>}
                </div>
              </div>
              <button
                type="button"
                onClick={() => setRevokeTarget(s)}
                disabled={Boolean(s.current) || busyJti === s.jti}
                title={s.current ? t('sessions.cannot_revoke_current') : undefined}
                className="flex flex-shrink-0 items-center gap-1 rounded-xl border border-red-200 px-3 py-1.5 text-xs font-bold text-red-500 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-red-900/40 dark:text-red-300 dark:hover:bg-red-900/20"
              >
                <Trash2 size={12} />
                {t('sessions.revoke_btn')}
              </button>
            </div>
          ))}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(revokeTarget)}
        title={t('sessions.revoke_btn')}
        description={t('sessions.revoke_confirm')}
        confirmLabel={t('sessions.revoke_btn')}
        tone="danger"
        loading={Boolean(busyJti)}
        onConfirm={() => void executeRevokeSingle()}
        onCancel={() => {
          if (!busyJti) setRevokeTarget(null)
        }}
      />

      <ConfirmActionModal
        open={revokeAllOpen}
        title={t('sessions.revoke_all_btn')}
        description={t('sessions.revoke_all_confirm')}
        confirmLabel={t('sessions.revoke_all_btn')}
        tone="danger"
        loading={revokingAll}
        onConfirm={() => void executeRevokeAll()}
        onCancel={() => {
          if (!revokingAll) setRevokeAllOpen(false)
        }}
      />
    </div>
  )
}
