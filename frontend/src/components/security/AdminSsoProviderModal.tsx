'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Modal editor for creating or updating OIDC/OAuth2 user-login SSO providers with discovery support.
 * JA: OIDC ディスカバリー自動入力対応のユーザーログイン用 SSO プロバイダ作成・編集モーダル。
 */

import { useState } from 'react'
import { Compass, X } from 'lucide-react'
import toast from 'react-hot-toast'
import Tooltip from '@/components/Tooltip'
import { useI18n } from '@/contexts/I18nContext'
import { ssoApi, type SsoAdminProvider, type SsoPreset, type SsoProviderPayload } from '@/lib/api/sso'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import { SsoJitRoleChips, SsoOidcQuickTemplateBar, type OidcQuickTemplate } from './SsoProviderQuickPresets'

const PRESET_DEFAULTS: Record<SsoPreset, Partial<SsoProviderPayload>> = {
  oidc: { scopes: 'openid profile email', issuer_url: '', authorization_endpoint: '', token_endpoint: '', userinfo_endpoint: '', jwks_uri: '' },
  google: {
    issuer_url: 'https://accounts.google.com',
    authorization_endpoint: 'https://accounts.google.com/o/oauth2/v2/auth',
    token_endpoint: 'https://oauth2.googleapis.com/token',
    userinfo_endpoint: 'https://openidconnect.googleapis.com/v1/userinfo',
    jwks_uri: 'https://www.googleapis.com/oauth2/v3/certs',
    scopes: 'openid profile email',
  },
  github: {
    issuer_url: 'https://github.com',
    authorization_endpoint: 'https://github.com/login/oauth/authorize',
    token_endpoint: 'https://github.com/login/oauth/access_token',
    userinfo_endpoint: 'https://api.github.com/user',
    jwks_uri: '',
    scopes: 'read:user user:email',
  },
  discord: {
    issuer_url: 'https://discord.com',
    authorization_endpoint: 'https://discord.com/api/oauth2/authorize',
    token_endpoint: 'https://discord.com/api/oauth2/token',
    userinfo_endpoint: 'https://discord.com/api/users/@me',
    jwks_uri: '',
    scopes: 'identify email',
  },
}

const INPUT_CLS =
  'w-full rounded-xl border-2 border-pastel-blue/40 bg-white px-3 py-1.5 text-xs font-semibold text-gray-800 focus:border-pastel-blue focus:outline-none disabled:opacity-50 dark:border-dream-border dark:bg-dream-bg dark:text-white dark:focus:border-dream-neon-blue'

interface AdminSsoProviderModalProps {
  initial: SsoAdminProvider | null
  onClose: () => void
  onSaved: () => void
}

function TipLabel({ text, tip, warning }: { text: string; tip?: string; warning?: boolean }) {
  return (
    <label className="mb-1 flex items-center gap-1 text-xs font-bold text-gray-600 dark:text-gray-300">
      <span>{text}</span>
      {tip && <Tooltip variant={warning ? 'warning' : 'default'} text={tip} />}
    </label>
  )
}

export default function AdminSsoProviderModal({ initial, onClose, onSaved }: AdminSsoProviderModalProps) {
  const { t } = useI18n()
  const isEdit = Boolean(initial)
  const [slug, setSlug] = useState(initial?.slug || '')
  const [displayName, setDisplayName] = useState(initial?.display_name || '')
  const [preset, setPreset] = useState<SsoPreset>(initial?.preset || 'oidc')
  const [enabled, setEnabled] = useState(initial?.enabled ?? true)
  const [issuerUrl, setIssuerUrl] = useState(initial?.issuer_url || '')
  const [authEp, setAuthEp] = useState(initial?.authorization_endpoint || '')
  const [tokenEp, setTokenEp] = useState(initial?.token_endpoint || '')
  const [userinfoEp, setUserinfoEp] = useState(initial?.userinfo_endpoint || '')
  const [jwksUri, setJwksUri] = useState(initial?.jwks_uri || '')
  const [clientId, setClientId] = useState(initial?.client_id || '')
  const [clientSecret, setClientSecret] = useState('')
  const [scopes, setScopes] = useState(initial?.scopes || 'openid profile email')
  const [pkceRequired, setPkceRequired] = useState(initial?.pkce_required ?? true)
  const [jitEnabled, setJitEnabled] = useState(initial?.jit_enabled ?? false)
  const [jitDefaultRole, setJitDefaultRole] = useState(initial?.jit_default_role || 'viewer')
  const [jitRequireApproval, setJitRequireApproval] = useState(initial?.jit_require_approval ?? false)
  const [trustIdpMfa, setTrustIdpMfa] = useState(initial?.trust_idp_mfa ?? false)
  const [allowPrivateHosts, setAllowPrivateHosts] = useState(initial?.allow_private_idp_hosts ?? false)
  const [discovering, setDiscovering] = useState(false)
  const [saving, setSaving] = useState(false)

  const handlePresetChange = (nextPreset: SsoPreset) => {
    setPreset(nextPreset)
    const def = PRESET_DEFAULTS[nextPreset]
    setIssuerUrl(def.issuer_url || '')
    setAuthEp(def.authorization_endpoint || '')
    setTokenEp(def.token_endpoint || '')
    setUserinfoEp(def.userinfo_endpoint || '')
    setJwksUri(def.jwks_uri || '')
    setScopes(def.scopes || 'openid profile email')
  }

  const handleQuickTemplate = (tpl: OidcQuickTemplate) => {
    setPreset('oidc')
    if (!isEdit && !slug.trim()) setSlug(tpl.slug)
    if (!displayName.trim()) setDisplayName(tpl.displayName)
    setIssuerUrl(tpl.issuerUrl)
    setScopes(tpl.scopes)
  }

  const handleDiscover = async () => {
    if (!issuerUrl.trim() || discovering) return
    setDiscovering(true)
    try {
      const res = await ssoApi.discover(issuerUrl.trim(), allowPrivateHosts)
      setIssuerUrl(res.data.issuer_url || issuerUrl.trim())
      setAuthEp(res.data.authorization_endpoint || '')
      setTokenEp(res.data.token_endpoint || '')
      setUserinfoEp(res.data.userinfo_endpoint || '')
      setJwksUri(res.data.jwks_uri || '')
      toast.success(t('admin.sso.discover_success'))
    } catch (err: unknown) {
      toast.error(extractErrorMessage(err, t('admin.sso.discover_error'), t))
    } finally {
      setDiscovering(false)
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (saving) return
    setSaving(true)
    try {
      const base: SsoProviderPayload = {
        display_name: displayName.trim(),
        preset, enabled,
        issuer_url: issuerUrl.trim(),
        authorization_endpoint: authEp.trim(),
        token_endpoint: tokenEp.trim(),
        userinfo_endpoint: userinfoEp.trim(),
        jwks_uri: jwksUri.trim(),
        client_id: clientId.trim(),
        scopes: scopes.trim(),
        pkce_required: pkceRequired,
        jit_enabled: jitEnabled,
        jit_default_role: jitDefaultRole.trim() || 'viewer',
        jit_require_approval: jitRequireApproval,
        trust_idp_mfa: trustIdpMfa,
        allow_private_idp_hosts: allowPrivateHosts,
        display_order: initial?.display_order ?? 0,
      }
      if (clientSecret.trim()) base.client_secret = clientSecret.trim()
      if (isEdit && initial) await ssoApi.updateProvider(initial.id, base)
      else await ssoApi.createProvider({ ...base, slug: slug.trim().toLowerCase() })
      toast.success(t('admin.sso.save_success'))
      onSaved()
    } catch (err: unknown) {
      if (isReauthCancelled(err)) return
      toast.error(extractErrorMessage(err, t('admin.sso.save_error'), t))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-sm">
      <div className="card-puffy max-h-[90vh] w-full max-w-2xl space-y-4 overflow-y-auto p-6">
        <div className="flex items-center justify-between border-b border-pastel-blue/20 pb-3 dark:border-dream-border">
          <h3 className="text-base font-black text-gray-800 dark:text-white">
            {isEdit ? t('admin.sso.edit_title') : t('admin.sso.add_title')}
          </h3>
          <button type="button" onClick={onClose} className="text-gray-400 hover:text-gray-600 dark:hover:text-white" aria-label={t('common.cancel')}>
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          {!isEdit && <SsoOidcQuickTemplateBar onSelect={handleQuickTemplate} />}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <TipLabel text={t('admin.sso.preset_label')} />
              <select value={preset} onChange={(e) => handlePresetChange(e.target.value as SsoPreset)} className={INPUT_CLS}>
                <option value="oidc">{t('admin.sso.preset_oidc')}</option>
                <option value="google">Google</option>
                <option value="github">GitHub</option>
                <option value="discord">Discord</option>
              </select>
            </div>
            <div>
              <TipLabel text={t('admin.sso.slug_label')} tip={t('admin.sso.slug_tip')} />
              <input type="text" required disabled={isEdit} value={slug} onChange={(e) => setSlug(e.target.value)} placeholder="authentik" className={INPUT_CLS} />
            </div>
            <div>
              <TipLabel text={t('admin.sso.display_name_label')} />
              <input type="text" required value={displayName} onChange={(e) => setDisplayName(e.target.value)} placeholder="Authentik SSO" className={INPUT_CLS} />
            </div>
          </div>

          <div className="flex flex-col items-end gap-2 sm:flex-row">
            <div className="w-full flex-1">
              <TipLabel text={t('admin.sso.issuer_label')} />
              <input type="url" value={issuerUrl} onChange={(e) => setIssuerUrl(e.target.value)} placeholder="https://auth.example.com/application/o/sectortail/" className={INPUT_CLS} />
            </div>
            {preset === 'oidc' && (
              <button type="button" onClick={handleDiscover} disabled={discovering || !issuerUrl.trim()} className="btn-puffy inline-flex shrink-0 items-center gap-1.5 px-3.5 py-2 text-xs font-black text-gray-700 disabled:opacity-50 dark:text-gray-900">
                <Compass size={14} />
                <span>{discovering ? t('common.loading') : t('admin.sso.discover_btn')}</span>
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div><TipLabel text={t('admin.sso.auth_endpoint_label')} /><input type="url" required value={authEp} onChange={(e) => setAuthEp(e.target.value)} className={INPUT_CLS} /></div>
            <div><TipLabel text={t('admin.sso.token_endpoint_label')} /><input type="url" required value={tokenEp} onChange={(e) => setTokenEp(e.target.value)} className={INPUT_CLS} /></div>
            <div><TipLabel text={t('admin.sso.userinfo_endpoint_label')} /><input type="url" value={userinfoEp} onChange={(e) => setUserinfoEp(e.target.value)} className={INPUT_CLS} /></div>
            <div><TipLabel text={t('admin.sso.jwks_uri_label')} tip={t('admin.sso.jwks_uri_tip')} /><input type="url" required={preset === 'oidc' || preset === 'google'} value={jwksUri} onChange={(e) => setJwksUri(e.target.value)} className={INPUT_CLS} /></div>
            <div><TipLabel text={t('admin.sso.client_id_label')} /><input type="text" required value={clientId} onChange={(e) => setClientId(e.target.value)} className={INPUT_CLS} /></div>
            <div>
              <TipLabel text={`${t('admin.sso.client_secret_label')}${initial?.has_client_secret ? ` (${t('admin.sso.secret_saved_hint')})` : ''}`} />
              <input type="password" value={clientSecret} onChange={(e) => setClientSecret(e.target.value)} placeholder={initial?.has_client_secret ? '••••••••' : ''} className={INPUT_CLS} />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <TipLabel text={t('admin.sso.scopes_label')} tip={t('admin.sso.scopes_tip')} />
              <input type="text" value={scopes} onChange={(e) => setScopes(e.target.value)} className={INPUT_CLS} />
            </div>
            <div>
              <TipLabel text={t('admin.sso.jit_role_label')} tip={t('admin.sso.jit_default_role_tip')} />
              <input type="text" value={jitDefaultRole} onChange={(e) => setJitDefaultRole(e.target.value)} disabled={!jitEnabled} className={INPUT_CLS} />
              <SsoJitRoleChips value={jitDefaultRole} disabled={!jitEnabled} onSelect={setJitDefaultRole} />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-2 pt-1 text-xs font-bold text-gray-600 sm:grid-cols-2 dark:text-gray-300">
            <label className="flex cursor-pointer items-center gap-2"><input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} className="h-4 w-4 accent-pastel-blue" /><span>{t('admin.sso.enabled_label')}</span></label>
            <label className="flex cursor-pointer items-center gap-1.5"><input type="checkbox" checked={pkceRequired} onChange={(e) => setPkceRequired(e.target.checked)} className="h-4 w-4 accent-pastel-blue" /><span>{t('admin.sso.pkce_label')}</span><Tooltip text={t('admin.sso.pkce_tip')} /></label>
            <label className="flex cursor-pointer items-center gap-1.5"><input type="checkbox" checked={jitEnabled} onChange={(e) => setJitEnabled(e.target.checked)} className="h-4 w-4 accent-pastel-blue" /><span>{t('admin.sso.jit_enabled_label')}</span><Tooltip text={t('admin.sso.jit_enabled_tip')} /></label>
            <label className="flex cursor-pointer items-center gap-1.5"><input type="checkbox" checked={jitRequireApproval} disabled={!jitEnabled} onChange={(e) => setJitRequireApproval(e.target.checked)} className="h-4 w-4 accent-pastel-blue" /><span>{t('admin.sso.jit_approval_label')}</span><Tooltip text={t('admin.sso.jit_approval_tip')} /></label>
            <label className="flex cursor-pointer items-center gap-1.5"><input type="checkbox" checked={trustIdpMfa} onChange={(e) => setTrustIdpMfa(e.target.checked)} className="h-4 w-4 accent-pastel-blue" /><span>{t('admin.sso.trust_idp_mfa_label')}</span><Tooltip variant="warning" text={t('admin.sso.trust_idp_mfa_tip')} /></label>
            <label className="flex cursor-pointer items-center gap-1.5"><input type="checkbox" checked={allowPrivateHosts} onChange={(e) => setAllowPrivateHosts(e.target.checked)} className="h-4 w-4 accent-pastel-blue" /><span>{t('admin.sso.allow_private_label')}</span><Tooltip variant="warning" text={t('admin.sso.allow_private_tip')} /></label>
          </div>

          <div className="flex justify-end gap-2 border-t border-pastel-blue/20 pt-3 dark:border-dream-border">
            <button type="button" onClick={onClose} disabled={saving} className="rounded-2xl border-2 border-pastel-blue/40 px-4 py-2 text-xs font-bold text-gray-600 disabled:opacity-50 dark:border-dream-border dark:text-gray-300">{t('common.cancel')}</button>
            <button type="submit" disabled={saving} className="btn-puffy btn-puffy-green px-5 py-2 text-xs font-black text-gray-700 disabled:opacity-50 dark:text-gray-900">{saving ? t('common.saving') : t('common.save')}</button>
          </div>
        </form>
      </div>
    </div>
  )
}
