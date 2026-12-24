'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Lets people sign in with an account of another service. For the known services only the ID and secret are needed;
 *     for others the endpoints are looked up from the issuer URL while saving.
 * JA: ほかのサービスのアカウントでログインできるようにする設定。よく使うサービスでは ID とシークレットだけでよく、
 *     それ以外は、保存するときに Issuer URL からエンドポイントを調べる。
 */
import { useEffect, useId, useState, type FormEvent } from 'react'
import toast from 'react-hot-toast'
import { OIDC_EXAMPLES, SSO_DEFAULTS, SSO_SERVICE_NAMES, slugFromName } from '@/components/security/ssoPresets'
import AdvancedSection from '@/components/ui/AdvancedSection'
import CopyField from '@/components/ui/CopyField'
import Dialog from '@/components/ui/Dialog'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import Switch from '@/components/ui/Switch'
import { useI18n } from '@/contexts/I18nContext'
import { roleApi } from '@/lib/api'
import { ssoApi, type SsoAdminProvider, type SsoPreset, type SsoProviderPayload } from '@/lib/api/sso'
import { isReauthCancelled } from '@/lib/reauth'
import { extractErrorMessage } from '@/lib/utils'
import type { Role } from '@/types'

interface AdminSsoProviderModalProps {
  initial: SsoAdminProvider | null
  callbackUrl: string
  onClose: () => void
  onSaved: () => void
}

type Form = Omit<SsoProviderPayload, 'slug' | 'client_secret'>
const ENDPOINTS = ['authorization_endpoint', 'token_endpoint', 'userinfo_endpoint', 'jwks_uri'] as const

function initialForm(provider: SsoAdminProvider | null): Form {
  return {
    display_name: provider?.display_name ?? '',
    preset: provider?.preset ?? 'google',
    enabled: provider?.enabled ?? true,
    issuer_url: provider?.issuer_url ?? SSO_DEFAULTS.google.issuer_url,
    authorization_endpoint: provider?.authorization_endpoint ?? SSO_DEFAULTS.google.authorization_endpoint,
    token_endpoint: provider?.token_endpoint ?? SSO_DEFAULTS.google.token_endpoint,
    userinfo_endpoint: provider?.userinfo_endpoint ?? SSO_DEFAULTS.google.userinfo_endpoint,
    jwks_uri: provider?.jwks_uri ?? SSO_DEFAULTS.google.jwks_uri,
    client_id: provider?.client_id ?? '',
    scopes: provider?.scopes ?? SSO_DEFAULTS.google.scopes,
    pkce_required: provider?.pkce_required ?? true,
    jit_enabled: provider?.jit_enabled ?? false,
    jit_default_role: provider?.jit_default_role || 'viewer',
    jit_require_approval: provider?.jit_require_approval ?? false,
    trust_idp_mfa: provider?.trust_idp_mfa ?? false,
    allow_private_idp_hosts: provider?.allow_private_idp_hosts ?? false,
    display_order: provider?.display_order ?? 0,
  }
}

export default function AdminSsoProviderModal({ initial, callbackUrl, onClose, onSaved }: AdminSsoProviderModalProps) {
  const { t } = useI18n()
  const formId = useId()
  const [form, setForm] = useState(() => initialForm(initial))
  const [slug, setSlug] = useState<string | null>(null)
  const [secret, setSecret] = useState('')
  const [roles, setRoles] = useState<Role[]>([])
  const [showEndpoints, setShowEndpoints] = useState(false)
  const [busy, setBusy] = useState(false)
  const patch = (changes: Partial<Form>) => setForm((current) => ({ ...current, ...changes }))
  const oidc = form.preset === 'oidc'
  const shownSlug = initial?.slug ?? slug ?? (oidc ? slugFromName(form.display_name) : form.preset)
  const roleNames = roles.filter((role) => role.name !== 'admin').map((role) => role.name)
  const roleMissing = form.jit_enabled && roles.length > 0 && !roleNames.includes(form.jit_default_role)

  useEffect(() => { roleApi.list().then(({ data }) => setRoles(data)).catch(() => {}) }, [])

  const text = (key: 'display_name' | 'issuer_url' | 'client_id' | 'scopes' | (typeof ENDPOINTS)[number]) => ({
    value: form[key],
    onChange: (event: { target: { value: string } }) => patch({ [key]: event.target.value }),
    className: INPUT_CLASS,
  })

  /** EN: Fill in the endpoints from the issuer URL. JA: Issuer URL からエンドポイントを調べて入力する。 */
  const discover = async (): Promise<Partial<Form> | null> => {
    try {
      const { data } = await ssoApi.discover(form.issuer_url.trim(), form.allow_private_idp_hosts)
      const found = { ...data, issuer_url: data.issuer_url || form.issuer_url.trim() }
      patch(found)
      toast.success(t('admin.sso.discover_success'))
      return found
    } catch (err) {
      setShowEndpoints(true)
      toast.error(extractErrorMessage(err, t('admin.sso.discover_error'), t))
      return null
    }
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    try {
      const incomplete = oidc && !(form.authorization_endpoint && form.token_endpoint && form.jwks_uri)
      const found = incomplete ? await discover() : {}
      if (!found) return
      const merged = { ...form, ...found }
      const payload: SsoProviderPayload = {
        ...merged,
        ...Object.fromEntries((['issuer_url', 'client_id', 'scopes', ...ENDPOINTS] as const).map((key) => [key, merged[key].trim()])),
        display_name: form.display_name.trim() || SSO_SERVICE_NAMES[form.preset],
        jit_default_role: form.jit_default_role.trim() || 'viewer',
        ...(secret.trim() && { client_secret: secret.trim() }),
      }
      await (initial ? ssoApi.updateProvider(initial.id, payload) : ssoApi.createProvider({ ...payload, slug: shownSlug.trim().toLowerCase() }))
      toast.success(t('admin.sso.save_success'))
      onSaved()
    } catch (err) {
      if (!isReauthCancelled(err)) toast.error(extractErrorMessage(err, t('admin.sso.save_error'), t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      closeOnBackdrop={false}
      title={t(initial ? 'admin.sso.edit_title' : 'admin.sso.add_title')}
      footer={(
        <>
          <button type="button" onClick={onClose} disabled={busy} className="btn-plain min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t('common.cancel')}</button>
          <button type="submit" form={formId} disabled={busy} className="btn-puffy min-h-12 flex-1 px-5 text-base disabled:opacity-50">{t(busy ? 'common.saving' : 'common.save')}</button>
        </>
      )}
    >
      <form id={formId} onSubmit={(event) => void submit(event)} className="space-y-5">
        <Field label={t('admin.sso.preset_label')}>
          <select value={form.preset} onChange={(event) => { const preset = event.target.value as SsoPreset; patch({ preset, ...SSO_DEFAULTS[preset] }) }} className={INPUT_CLASS}>
            {(['google', 'github', 'discord'] as const).map((key) => <option key={key} value={key}>{SSO_SERVICE_NAMES[key]}</option>)}
            <option value="oidc">{t('admin.sso.preset_oidc')}</option>
          </select>
        </Field>
        <CopyField label={t('admin.sso.callback_url_label')} value={callbackUrl} hint={t('admin.sso.callback_url_hint')} />
        {oidc && (
          <div className="space-y-2.5">
            <Field label={t('admin.sso.issuer_label')} hint={t('admin.sso.issuer_hint')}>
              <input type="url" required {...text('issuer_url')} placeholder={OIDC_EXAMPLES[0].issuerUrl} />
            </Field>
            {!initial && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm text-gray-600 dark:text-gray-300">{t('admin.sso.oidc_quick_title')}</span>
                {OIDC_EXAMPLES.map((item) => (
                  <button key={item.slug} type="button" onClick={() => patch({ issuer_url: item.issuerUrl, scopes: SSO_DEFAULTS.oidc.scopes, display_name: form.display_name || item.name })} className="btn-plain min-h-11 px-3.5 text-sm">{item.name}</button>
                ))}
              </div>
            )}
          </div>
        )}
        <Field label={t('admin.sso.client_id_label')}><input required {...text('client_id')} /></Field>
        <Field label={t('admin.sso.client_secret_label')} hint={initial?.has_client_secret ? t('admin.sso.secret_saved_hint') : undefined}>
          <input type="password" autoComplete="off" value={secret} onChange={(event) => setSecret(event.target.value)} className={INPUT_CLASS} />
        </Field>
        <Field label={t('admin.sso.display_name_label')} hint={t('admin.sso.display_name_hint')}><input {...text('display_name')} placeholder={SSO_SERVICE_NAMES[form.preset]} /></Field>
        <Switch checked={form.enabled} onChange={(enabled) => patch({ enabled })} label={t('admin.sso.enabled_label')} />
        <Switch checked={form.jit_enabled} onChange={(jit_enabled) => patch({ jit_enabled })} label={t('admin.sso.jit_enabled_label')} description={t('admin.sso.jit_enabled_tip')} />
        {form.jit_enabled && (
          <div className="space-y-4 rounded-2xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
            <Switch checked={form.jit_require_approval} onChange={(jit_require_approval) => patch({ jit_require_approval })} label={t('admin.sso.jit_approval_label')} description={t('admin.sso.jit_approval_tip')} />
            <Field label={t('admin.sso.jit_role_label')} error={roleMissing ? t('admin.sso.jit_role_missing', { name: form.jit_default_role }) : undefined}>
              <select value={form.jit_default_role} onChange={(event) => patch({ jit_default_role: event.target.value })} className={INPUT_CLASS}>
                {!roleNames.includes(form.jit_default_role) && <option value={form.jit_default_role}>{form.jit_default_role}</option>}
                {roleNames.map((name) => <option key={name} value={name}>{name}</option>)}
              </select>
            </Field>
          </div>
        )}
        <AdvancedSection contents={[t('admin.sso.slug_label'), t('admin.sso.endpoints'), t('admin.sso.scopes_label'), t('admin.sso.trust_idp_mfa_label')]} forceOpen={showEndpoints}>
          <Field label={t('admin.sso.slug_label')} hint={t('admin.sso.slug_tip')}>
            <input value={shownSlug} disabled={Boolean(initial)} onChange={(event) => setSlug(event.target.value)} className={INPUT_CLASS} />
          </Field>
          {ENDPOINTS.map((key) => <Field key={key} label={t(`admin.sso.${key}_label`)}><input type="url" {...text(key)} /></Field>)}
          {oidc && <button type="button" onClick={() => void discover()} disabled={busy || !form.issuer_url.trim()} className="btn-plain min-h-11 px-4 text-sm disabled:opacity-50">{t('admin.sso.discover_btn')}</button>}
          <Field label={t('admin.sso.scopes_label')} hint={t('admin.sso.scopes_tip')}><input {...text('scopes')} /></Field>
          <Switch checked={form.pkce_required} onChange={(pkce_required) => patch({ pkce_required })} label={t('admin.sso.pkce_label')} description={t('admin.sso.pkce_tip')} />
          <Switch checked={form.trust_idp_mfa} onChange={(trust_idp_mfa) => patch({ trust_idp_mfa })} label={t('admin.sso.trust_idp_mfa_label')} description={t('admin.sso.trust_idp_mfa_tip')} />
          <Switch checked={form.allow_private_idp_hosts} onChange={(allow_private_idp_hosts) => patch({ allow_private_idp_hosts })} label={t('admin.sso.allow_private_label')} description={t('admin.sso.allow_private_tip')} />
        </AdvancedSection>
      </form>
    </Dialog>
  )
}
