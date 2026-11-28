'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Personal active sessions list card allowing inspection and revocation of other logged-in devices.
 * JA: 自分自身のアクティブセッション一覧を表示し、他端末の個別失効・一括ログアウトを行えるカード。
 */
import { useCallback, useEffect, useState } from 'react'
import { Globe, MonitorSmartphone, RefreshCw, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useI18n } from '@/contexts/I18nContext'
import { useAppSettings } from '@/contexts/SettingsContext'
import { securityApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

interface SessionEntry {
  jti: string
  ip_address?: string
  user_agent?: string
  device_info?: string
  os_info?: string
  browser_info?: string
  geo_region?: string
  created_at?: string | null
  last_seen_at?: string | null
  expires_at?: string | null
  current: boolean
}

type PendingSessionConfirm = { kind: 'one'; entry: SessionEntry } | { kind: 'others' } | null

/**
 * EN: Renders signed-in device sessions for the active user with modal confirmation prior to revocation.
 * JA: 自身の端末別ログインセッション一覧を描画し、確認モーダル後に個別または他端末の一括失効を実行。
 */
export default function PersonalSessionsCard() {
  const { t } = useI18n()
  const { formatDateTZ } = useAppSettings()
  const [sessions, setSessions] = useState<SessionEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [busyJti, setBusyJti] = useState<string | null>(null)
  const [revokingOthers, setRevokingOthers] = useState(false)
  const [pendingConfirm, setPendingConfirm] = useState<PendingSessionConfirm>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await securityApi.sessions()
      setSessions(Array.isArray(res.data) ? res.data : [])
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('sessions.load_failed'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    void load()
  }, [load])

  const executeConfirmed = async () => {
    if (!pendingConfirm) return
    if (pendingConfirm.kind === 'one') {
      const { entry } = pendingConfirm
      setBusyJti(entry.jti)
      try {
        await securityApi.revokeSession(entry.jti)
        toast.success(t('sessions.revoked'))
        setPendingConfirm(null)
        await load()
      } catch (e: unknown) {
        toast.error(extractErrorMessage(e, t('sessions.revoke_failed'), t))
      } finally {
        setBusyJti(null)
      }
      return
    }

    setRevokingOthers(true)
    try {
      await securityApi.revokeOthers()
      toast.success(t('sessions.revoked_others'))
      setPendingConfirm(null)
      await load()
    } catch (e: unknown) {
      toast.error(extractErrorMessage(e, t('sessions.revoke_others_failed'), t))
    } finally {
      setRevokingOthers(false)
    }
  }

  const renderClientSummary = (s: SessionEntry): string => {
    const parts = [s.device_info, s.os_info, s.browser_info].filter(Boolean)
    if (parts.length > 0) return parts.join(' / ')
    return s.user_agent || t('common.unknown')
  }

  const confirmBusy = Boolean(busyJti) || revokingOthers

  return (
    <div className="card-puffy p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MonitorSmartphone size={18} className="text-pastel-pink" />
          <h3 className="font-black text-gray-800 dark:text-white">{t('sessions.title')}</h3>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void load()}
            disabled={loading}
            className="rounded-xl border border-pastel-blue/30 bg-white p-2 shadow-sm disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface"
            title={t('common.refresh')}
            aria-label={t('common.refresh')}
          >
            <RefreshCw size={14} className={`text-gray-500 dark:text-gray-300 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button
            type="button"
            onClick={() => setPendingConfirm({ kind: 'others' })}
            disabled={revokingOthers || sessions.filter(s => !s.current).length === 0}
            className="rounded-xl border-2 border-red-200 px-3 py-1.5 text-xs font-bold text-red-500 hover:bg-red-50 disabled:opacity-50 dark:border-red-900/40 dark:hover:bg-red-900/20"
          >
            {t('sessions.revoke_others_btn')}
          </button>
        </div>
      </div>

      <p className="mb-4 text-xs text-gray-500 dark:text-gray-400">{t('sessions.desc')}</p>

      {loading ? (
        <LoadingSpinner className="py-8" />
      ) : sessions.length === 0 ? (
        <div className="py-8 text-center text-sm text-gray-400">{t('sessions.empty')}</div>
      ) : (
        <div className="space-y-2">
          {sessions.map(s => (
            <div
              key={s.jti}
              className="flex flex-wrap items-center gap-3 rounded-2xl border border-pastel-blue/20 bg-pastel-blue/10 p-3 dark:border-dream-border dark:bg-dream-surface"
            >
              <MonitorSmartphone size={18} className="flex-shrink-0 text-pastel-blue" />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="overflow-x-auto whitespace-nowrap text-sm font-bold text-gray-800 dark:text-white">
                    {renderClientSummary(s)}
                  </span>
                  {s.current && (
                    <span className="flex-shrink-0 rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-black text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300">
                      {t('sessions.current_badge')}
                    </span>
                  )}
                </div>
                <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-gray-500 dark:text-gray-400">
                  <span className="font-mono">{s.ip_address || '-'}</span>
                  {s.geo_region && (
                    <span className="inline-flex items-center gap-1">
                      <Globe size={11} />
                      {s.geo_region}
                    </span>
                  )}
                  {s.last_seen_at && <span>{t('sessions.last_seen_label')}: {formatDateTZ(s.last_seen_at)}</span>}
                  {s.expires_at && <span>{t('sessions.expires_label')}: {formatDateTZ(s.expires_at)}</span>}
                </div>
              </div>
              {!s.current && (
                <button
                  type="button"
                  onClick={() => setPendingConfirm({ kind: 'one', entry: s })}
                  disabled={busyJti === s.jti}
                  className="flex flex-shrink-0 items-center gap-1 rounded-xl border border-red-200 px-3 py-1.5 text-xs font-bold text-red-500 hover:bg-red-50 disabled:opacity-50 dark:border-red-900/40 dark:hover:bg-red-900/20"
                >
                  <Trash2 size={12} />
                  {t('sessions.revoke_btn')}
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(pendingConfirm)}
        title={pendingConfirm?.kind === 'others' ? t('sessions.revoke_others_btn') : t('sessions.revoke_btn')}
        description={
          pendingConfirm?.kind === 'others'
            ? t('sessions.revoke_others_confirm')
            : t('sessions.revoke_confirm')
        }
        confirmLabel={
          pendingConfirm?.kind === 'others' ? t('sessions.revoke_others_btn') : t('sessions.revoke_btn')
        }
        tone="danger"
        loading={confirmBusy}
        onConfirm={() => void executeConfirmed()}
        onCancel={() => {
          if (!confirmBusy) setPendingConfirm(null)
        }}
      />
    </div>
  )
}
