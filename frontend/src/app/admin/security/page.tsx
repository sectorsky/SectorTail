'use client'
/**
 * [今回追加] セキュリティ設定ページ (/admin/security)。
 *
 * ・MFA (TOTP) の設定 / 解除 (components/security/MfaSetupCard)
 * ・アクティブセッションの一覧表示 / 個別失効 / 他端末一括ログアウト
 *
 * 表示権限は user.read (サイドバーの他の管理項目と同じ粒度)。
 * バックエンド側では各 API が「自分自身の情報のみ」を返すため、
 * 最終的な強制は API 側で行われる。
 */
import { useCallback, useEffect, useState } from 'react'
import { MonitorSmartphone, RefreshCw, ShieldCheck, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'

import AppLayout from '@/components/layout/AppLayout'
import MfaSetupCard from '@/components/security/MfaSetupCard'
// [今回追加] 管理者向け: 全ユーザーのアクティブセッション管理 (8)
import AdminSessionsCard from '@/components/security/AdminSessionsCard'
import { useAppSettings } from '@/contexts/SettingsContext'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { securityApi } from '@/lib/api'
import { extractErrorMessage } from '@/lib/utils'

interface SessionInfo {
  jti: string
  ip_address: string
  user_agent: string
  created_at?: string | null
  last_seen_at?: string | null
  expires_at?: string | null
  current: boolean
}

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

        {/* MFA 設定 */}
        <MfaSetupCard />

        {/* セッション管理 */}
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
                    {/* [今回改修④] User-Agent は長大になりうるため、バッジ行から
                        切り離して横スクロール可能な専用領域に移動する。
                        これにより「この端末」バッジが縦長に潰されない。 */}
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
        {/* [今回追加] 管理者向け: 全ユーザーのアクティブセッション管理 (8)。
            管理者機能のため対象ユーザーの権限レベルによる制限はない (8.5)。 */}
        {user?.role === 'admin' && <AdminSessionsCard />}
      </div>
    </AppLayout>
  )
}
