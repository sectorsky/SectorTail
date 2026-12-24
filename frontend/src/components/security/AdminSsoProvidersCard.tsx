'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Other services whose accounts can be used to sign in to SectorTail.
 * JA: SectorTail へのログインに使える、外部サービスのアカウントの一覧。
 */
import { useCallback, useEffect, useState } from 'react'
import { LogIn, Pencil, Plus, Trash2 } from 'lucide-react'
import toast from 'react-hot-toast'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import LoadingSpinner from '@/components/LoadingSpinner'
import AdminSsoProviderModal from '@/components/security/AdminSsoProviderModal'
import { SSO_SERVICE_NAMES } from '@/components/security/ssoPresets'
import ActionMenu from '@/components/ui/ActionMenu'
import SectionCard from '@/components/ui/SectionCard'
import StatusPill from '@/components/ui/StatusPill'
import { useI18n } from '@/contexts/I18nContext'
import { ssoApi, type SsoAdminProvider } from '@/lib/api/sso'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'

export default function AdminSsoProvidersCard() {
  const { t } = useI18n()
  const [providers, setProviders] = useState<SsoAdminProvider[] | null>(null)
  const [editor, setEditor] = useState<{ provider: SsoAdminProvider | null } | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<SsoAdminProvider | null>(null)
  const [busy, setBusy] = useState(false)
  const [origin, setOrigin] = useState('')
  useEffect(() => { setOrigin(window.location.origin) }, [])

  const load = useCallback(async () => {
    try {
      const { data } = await ssoApi.listAdminProviders()
      setProviders(Array.isArray(data) ? data : [])
    } catch (err) {
      setProviders((current) => current ?? [])
      toast.error(extractErrorMessage(err, t('admin.sso.load_error'), t))
    }
  }, [t])
  useEffect(() => { void load() }, [load])

  const remove = async () => {
    if (!deleteTarget) return
    setBusy(true)
    try {
      await ssoApi.deleteProvider(deleteTarget.id)
      toast.success(t('admin.sso.delete_success'))
      setDeleteTarget(null)
      await load()
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('admin.sso.delete_error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <SectionCard
      title={t('admin.sso.title')}
      icon={LogIn}
      description={t('admin.sso.desc')}
      actions={(
        <button type="button" onClick={() => setEditor({ provider: null })} className="btn-puffy inline-flex min-h-11 items-center gap-2 px-5 text-sm">
          <Plus size={18} aria-hidden="true" /> {t('admin.sso.add_btn')}
        </button>
      )}
    >
      {!providers ? <LoadingSpinner size="sm" className="py-4" /> : providers.length === 0 ? (
        <p className="text-sm font-semibold text-gray-700 dark:text-gray-200">{t('admin.sso.empty')}</p>
      ) : (
        <ul className="space-y-2.5">
          {providers.map((provider) => (
            <li key={provider.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
              <div className="min-w-0 flex-1 basis-52">
                <p className="flex flex-wrap items-center gap-2 text-base font-extrabold text-gray-800 dark:text-white">
                  {provider.display_name}
                  <StatusPill status={provider.enabled ? 'running' : 'stopped'} label={t(provider.enabled ? 'admin.sso.status_enabled' : 'admin.sso.status_disabled')} />
                </p>
                <p className="break-all text-sm text-gray-600 dark:text-gray-300">
                  {[SSO_SERVICE_NAMES[provider.preset], provider.slug, provider.issuer_url || provider.authorization_endpoint, provider.jit_enabled && t('admin.sso.jit_summary', { role: provider.jit_default_role })].filter(Boolean).join(' / ')}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button type="button" onClick={() => setEditor({ provider })} aria-label={t('rbac.edit_name', { name: provider.display_name })} className="btn-plain inline-flex min-h-11 items-center gap-2 px-4 text-sm">
                  <Pencil size={16} aria-hidden="true" /> {t('common.edit')}
                </button>
                <ActionMenu label={t('users.more_actions', { name: provider.display_name })} items={[{ key: 'delete', label: t('common.delete'), icon: Trash2, danger: true, onSelect: () => setDeleteTarget(provider) }]} />
              </div>
            </li>
          ))}
        </ul>
      )}
      {editor && <AdminSsoProviderModal initial={editor.provider} callbackUrl={`${origin}/auth/sso/callback`} onClose={() => setEditor(null)} onSaved={() => { setEditor(null); void load() }} />}
      <ConfirmActionModal
        open={Boolean(deleteTarget)}
        title={t('admin.sso.delete_confirm_title')}
        description={t('admin.sso.delete_confirm_desc', { name: deleteTarget?.display_name || '' })}
        confirmLabel={t('common.delete')}
        tone="danger"
        loading={busy}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => void remove()}
      />
    </SectionCard>
  )
}
