'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Accounts of other services that can be used to sign in as the reader. Hidden when none are set up.
 * JA: 自分のログインに使える、外部サービスのアカウント。使えるサービスが設定されていない場合は表示しない。
 */
import { useCallback, useEffect, useState } from 'react'
import { Link2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import SectionCard from '@/components/ui/SectionCard'
import { useAuth } from '@/contexts/AuthContext'
import { useI18n } from '@/contexts/I18nContext'
import { ssoApi, type SsoAvailableProvider, type SsoLinkItem } from '@/lib/api/sso'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'

export default function SsoLinksCard() {
  const { t } = useI18n()
  const { user } = useAuth()
  const [providers, setProviders] = useState<SsoAvailableProvider[]>([])
  const [busySlug, setBusySlug] = useState<string | null>(null)
  const [unlinkTarget, setUnlinkTarget] = useState<SsoLinkItem | null>(null)

  const load = useCallback(async () => {
    try {
      const { data } = await ssoApi.getMyLinks()
      setProviders(Array.isArray(data?.providers) ? data.providers : [])
    } catch (err) {
      toast.error(extractErrorMessage(err, t('security.sso.load_error'), t))
    }
  }, [t])
  useEffect(() => { void load() }, [load])
  if (providers.length === 0) return null

  const link = async (slug: string) => {
    setBusySlug(slug)
    try {
      const { data } = await ssoApi.authorize(slug, { redirect_uri: `${window.location.origin}/auth/sso/callback`, mode: 'link', next_path: '/security' })
      window.location.assign(data.authorize_url)
    } catch (err) {
      toast.error(extractErrorMessage(err, t('security.sso.link_error'), t))
      setBusySlug(null)
    }
  }
  const unlink = async () => {
    if (!unlinkTarget) return
    setBusySlug(unlinkTarget.provider_slug)
    try {
      await ssoApi.unlink(unlinkTarget.id)
      toast.success(t('security.sso.unlink_success'))
      setUnlinkTarget(null)
      await load()
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('security.sso.unlink_error'), t))
    } finally {
      setBusySlug(null)
    }
  }

  return (
    <SectionCard title={t('security.sso.title')} icon={Link2} description={t('security.sso.desc')}>
      <ul className="space-y-2.5">
        {providers.map((provider) => (
          <li key={provider.slug} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
            <div className="min-w-0">
              <p className="text-sm font-bold text-gray-800 dark:text-white">{provider.display_name}</p>
              <p className="break-all text-sm text-gray-600 dark:text-gray-300">
                {provider.link ? t('security.sso.linked_as', { name: provider.link.provider_username || provider.link.provider_email || provider.link.subject }) : t('security.sso.not_linked_badge')}
              </p>
            </div>
            {provider.link ? (
              <button type="button" onClick={() => setUnlinkTarget(provider.link)} disabled={busySlug !== null} className="btn-plain min-h-11 px-4 text-sm text-red-700 disabled:opacity-50 dark:text-red-300">{t('security.sso.unlink_btn')}</button>
            ) : (
              <button type="button" onClick={() => void link(provider.slug)} disabled={busySlug !== null || user?.must_change_password} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-50">{t(busySlug === provider.slug ? 'auth.sso.redirecting' : 'security.sso.link_btn')}</button>
            )}
          </li>
        ))}
      </ul>
      <ConfirmActionModal
        open={Boolean(unlinkTarget)}
        title={t('security.sso.unlink_confirm_title')}
        description={t('security.sso.unlink_confirm_desc', { name: unlinkTarget?.provider_name || '' })}
        confirmLabel={t('security.sso.unlink_btn')}
        tone="danger"
        loading={busySlug !== null}
        onCancel={() => setUnlinkTarget(null)}
        onConfirm={() => void unlink()}
      />
    </SectionCard>
  )
}
