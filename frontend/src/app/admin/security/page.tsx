'use client'

/**
 * EN: Security settings page (/admin/security) managing TOTP MFA and active sessions.
 * JA: TOTP二要素認証 (MFA) の設定とアクティブセッション管理を提供するセキュリティ設定ページ (/admin/security)。
 */
import { useCallback, useEffect, useState } from 'react'
import { MonitorSmartphone, RefreshCw, ShieldCheck, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import MfaSetupCard from '@/components/security/MfaSetupCard'
// EN: Administrator card for managing active sessions across all users.
// JA: 全ユーザーのアクティブセッションを管理する管理者専用カード。
import AdminSessionsCard from '@/components/security/AdminSessionsCard'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { securityApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

/**
 * EN: Session information schema for authenticated user connections.
 * JA: 認証済みユーザー接続のセッション情報スキーマ。
 */
interface SessionInfo {
  jti: string
  ip_address: string
  user_agent: string
  created_at?: string | null
  last_seen_at?: string | null
  expires_at?: string | null
  current: boolean
}

/**
 * EN: Security settings page component.
 * JA: セキュリティ設定ページコンポーネント。
 */
export default function SecurityPage() {
  const { t } = useI18n()
  const { user } = useAuth()
  const { formatDateTZ } = useAppSettings()
  const [sessions, setSessions] = useState<SessionInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [busyJti, setBusyJti] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await securityApi.sessions()
      setSessions(res.data)
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('sessions.load_failed'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => { load() }, [load])

  const revoke = async (s: SessionInfo) => {
    if (busyJti) return
    if (!window.confirm(t('sessions.revoke_confirm'))) return
    setBusyJti(s.jti)
    try {
      await securityApi.revokeSession(s.jti)
      toast.success(t('sessions.revoked'))
      await load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('sessions.revoke_failed'), t))
    } finally {
      setBusyJti(null)
    }
  }

  const revokeOthers = async () => {
    if (!window.confirm(t('sessions.revoke_others_confirm'))) return
    try {
      await securityApi.revokeOthers()
      toast.success(t('sessions.revoked_others'))
      await load()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('sessions.revoke_others_failed'), t))
    }
  }

  return (
    <AppLayout requiredPermission="user.read" title={t('security.title')}>
      <div className="mx-auto max-w-3xl space-y-5">
        <div className="flex items-center gap-3">
          <ShieldCheck size={20} className="text-pastel-pink" />
          <div>
            <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('security.title')}</h2>
            <p className="text-xs text-gray-400">{t('security.desc')}</p>
          </div>
        </div>

        {/* EN: MFA configuration card. / JA: MFA設定カード。 */}
        <MfaSetupCard />

        {/* EN: Active sessions management card. / JA: アクティブセッション管理カード。 */}
        <div className="card-puffy p-5">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <MonitorSmartphone size={18} className="text-pastel-pink" />
              <h3 className="font-black text-gray-800 dark:text-white">{t('sessions.title')}</h3>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={load}
                className="rounded-xl border border-pastel-blue/30 bg-white p-2 shadow-sm dark:bg-dream-surface"
                title={t('common.refresh')}
              >
                <RefreshCw size={14} className={`text-gray-500 ${loading ? 'animate-spin' : ''}`} />
              </button>
              <button
                onClick={revokeOthers}
                className="rounded-xl border-2 border-red-200 px-3 py-1.5 text-xs font-bold text-red-500 hover:bg-red-50 dark:border-red-900/40 dark:hover:bg-red-900/20"
              >
                {t('sessions.revoke_others_btn')}
              </button>
            </div>
          </div>
          <p className="mb-4 text-xs text-gray-500 dark:text-gray-400">{t('sessions.desc')}</p>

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
                    {/* EN: Render user agent string in a horizontally scrollable container to prevent badge distortion.
                        JA: 「この端末」バッジの潰れを防ぐため、User-Agent文字列を横スクロール可能な専用領域に配置。 */}
                    <div className="flex items-center gap-2">
                      <span className="overflow-x-auto whitespace-nowrap text-sm font-bold text-gray-700 dark:text-white">
                        {s.user_agent || t('common.unknown')}
                      </span>
                      {s.current && (
                        <span className="flex-shrink-0 rounded-full bg-green-100 px-2 py-0.5 text-[10px] font-black text-green-600 dark:bg-green-900/30 dark:text-green-300">
                          {t('sessions.current_badge')}
                        </span>
                      )}
                    </div>
                    <div className="mt-0.5 flex flex-wrap gap-x-3 text-[11px] text-gray-400">
                      <span>{s.ip_address || '-'}</span>
                      {s.last_seen_at && (
                        <span>{t('sessions.last_seen_label')}: {formatDateTZ(s.last_seen_at)}</span>
                      )}
                      {s.expires_at && (
                        <span>{t('sessions.expires_label')}: {formatDateTZ(s.expires_at)}</span>
                      )}
                    </div>
                  </div>
                  {!s.current && (
                    <button
                      onClick={() => revoke(s)}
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
        </div>
        {/* EN: Administrator card for viewing and revoking active sessions across all users.
            JA: 全ユーザーのアクティブセッションを確認・失効できる管理者向け専用カード。 */}
        {user?.role === 'admin' && <AdminSessionsCard />}
      </div>
    </AppLayout>
  )
}
