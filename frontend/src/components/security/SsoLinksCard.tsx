'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Personal external SSO account linking and unlinking management card for /security.
 * JA: 個人アカウントセキュリティ画面 (/security) 用の外部 SSO アカウント紐付け・解除管理カード。
 */

import { useCallback, useEffect, useState } from 'react'
import { Link2, Unlink } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { ssoApi, type SsoAvailableProvider, type SsoLinkItem } from '@/lib/api/sso'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'

/**
 * EN: Displays configured SSO login providers alongside explicit Link/Unlink controls.
 * JA: 有効化済み外部 SSO プロバイダと明示的な連携追加・連携解除操作を描画する。
 */
export default function SsoLinksCard() {
  const { t } = useI18n()
  const { user } = useAuth()
  const [providers, setProviders] = useState<SsoAvailableProvider[]>([])
  const [loading, setLoading] = useState(true)
  const [busySlug, setBusySlug] = useState<string | null>(null)
  const [pendingUnlink, setPendingUnlink] = useState<SsoLinkItem | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const res = await ssoApi.getMyLinks()
      setProviders(Array.isArray(res.data?.providers) ? res.data.providers : [])
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('security.sso.load_error'), t))
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    void load()
  }, [load])

  if (!loading && providers.length === 0) {
    return null
  }

  const startLink = async (slug: string) => {
    if (busySlug || user?.must_change_password) return
    setBusySlug(slug)
    try {
      const redirectUri = `${window.location.origin}/auth/sso/callback`
      const res = await ssoApi.authorize(slug, {
        redirect_uri: redirectUri,
        mode: 'link',
        next_path: '/security',
      })
      window.location.assign(res.data.authorize_url)
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('security.sso.link_error'), t))
      setBusySlug(null)
    }
  }

  const confirmUnlink = async () => {
    if (!pendingUnlink || busySlug) return
    setBusySlug(pendingUnlink.provider_slug)
    try {
      await ssoApi.unlink(pendingUnlink.id)
      toast.success(t('security.sso.unlink_success'))
      setPendingUnlink(null)
      await load()
    } catch (err: unknown) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('security.sso.unlink_error'), t))
    } finally {
      setBusySlug(null)
    }
  }

  return (
    <div className="card-puffy p-5 space-y-4">
      <div className="flex items-center gap-2">
        <Link2 size={18} className="text-pastel-pink dark:text-dream-neon-pink" />
        <div>
          <h3 className="font-black text-gray-800 dark:text-white">{t('security.sso.title')}</h3>
          <p className="text-xs text-gray-500 dark:text-gray-400">{t('security.sso.desc')}</p>
        </div>
      </div>

      {loading ? (
        <LoadingSpinner size="sm" className="py-6" />
      ) : (
        <div className="space-y-2.5">
          {providers.map((p) => (
            <div
              key={p.slug}
              className="rounded-2xl border border-pastel-blue/30 dark:border-dream-border bg-white/60 dark:bg-dream-bg/50 px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3"
            >
              <div className="min-w-0 space-y-0.5">
                <div className="flex items-center gap-2">
                  <span className="font-black text-sm text-gray-800 dark:text-white">{p.display_name}</span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                      p.linked
                        ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-dream-neon-green'
                        : 'bg-pastel-blue/15 text-gray-500 dark:bg-dream-surface dark:text-gray-400'
                    }`}
                  >
                    {p.linked ? t('security.sso.linked_badge') : t('security.sso.not_linked_badge')}
                  </span>
                </div>
                {p.link && (
                  <p className="text-[11px] text-gray-500 dark:text-gray-400 truncate">
                    {p.link.provider_username || p.link.provider_email || p.link.subject}
                  </p>
                )}
              </div>

              {p.linked && p.link ? (
                <button
                  type="button"
                  onClick={() => setPendingUnlink(p.link)}
                  disabled={Boolean(busySlug)}
                  className="btn-puffy btn-puffy-danger px-3 py-1.5 text-xs font-bold text-white inline-flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Unlink size={13} />
                  <span>{t('security.sso.unlink_btn')}</span>
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => startLink(p.slug)}
                  disabled={Boolean(busySlug) || Boolean(user?.must_change_password)}
                  className="btn-puffy px-3 py-1.5 text-xs font-black text-gray-700 dark:text-gray-900 inline-flex items-center gap-1.5 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <Link2 size={13} />
                  <span>{busySlug === p.slug ? t('auth.sso.redirecting') : t('security.sso.link_btn')}</span>
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      <ConfirmActionModal
        open={Boolean(pendingUnlink)}
        title={t('security.sso.unlink_confirm_title')}
        description={t('security.sso.unlink_confirm_desc', { name: pendingUnlink?.provider_name || '' })}
        confirmLabel={t('security.sso.unlink_btn')}
        tone="danger"
        loading={Boolean(busySlug)}
        onCancel={() => setPendingUnlink(null)}
        onConfirm={confirmUnlink}
      />
    </div>
  )
}
