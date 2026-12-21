'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Quick OIDC IdP preset buttons (Authentik, Keycloak, Entra ID) and JIT role selection chips for SSO setup.
 * JA: OIDC プロバイダ用クイックテンプレート（Authentik / Keycloak / Entra ID）および JIT ロール選択チップ群。
 */

import { Sparkles } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'

export interface OidcQuickTemplate {
  id: 'authentik' | 'keycloak' | 'entra'
  label: string
  slug: string
  displayName: string
  issuerUrl: string
  scopes: string
}

export const OIDC_QUICK_TEMPLATES: readonly OidcQuickTemplate[] = [
  {
    id: 'authentik',
    label: 'Authentik',
    slug: 'authentik',
    displayName: 'Authentik SSO',
    issuerUrl: 'https://auth.example.com/application/o/sectortail/',
    scopes: 'openid profile email',
  },
  {
    id: 'keycloak',
    label: 'Keycloak',
    slug: 'keycloak',
    displayName: 'Keycloak SSO',
    issuerUrl: 'https://keycloak.example.com/realms/master',
    scopes: 'openid profile email',
  },
  {
    id: 'entra',
    label: 'Microsoft Entra ID',
    slug: 'entra-id',
    displayName: 'Microsoft Entra ID',
    issuerUrl: 'https://login.microsoftonline.com/<tenant-id>/v2.0',
    scopes: 'openid profile email',
  },
] as const

export const JIT_ROLE_SUGGESTIONS = ['viewer', 'operator', 'moderator'] as const

export function SsoOidcQuickTemplateBar({
  onSelect,
}: {
  onSelect: (tpl: OidcQuickTemplate) => void
}) {
  const { t } = useI18n()
  return (
    <div className="rounded-2xl border border-pastel-blue/30 bg-pastel-blue/10 p-2.5 dark:border-dream-border dark:bg-dream-bg/50">
      <p className="mb-1.5 flex items-center gap-1.5 text-[11px] font-black text-gray-700 dark:text-gray-200">
        <Sparkles size={12} className="text-pastel-pink dark:text-dream-neon-pink" />
        <span>{t('admin.sso.oidc_quick_title')}</span>
      </p>
      <div className="flex flex-wrap gap-1.5">
        {OIDC_QUICK_TEMPLATES.map((tpl) => (
          <button
            key={tpl.id}
            type="button"
            onClick={() => onSelect(tpl)}
            className="rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[11px] font-bold text-gray-700 hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200"
          >
            {tpl.label}
          </button>
        ))}
      </div>
      <p className="mt-1.5 text-[10.5px] text-gray-500 dark:text-gray-400">
        {t('admin.sso.oidc_quick_hint')}
      </p>
    </div>
  )
}

export function SsoJitRoleChips({
  value,
  disabled,
  onSelect,
}: {
  value: string
  disabled: boolean
  onSelect: (role: string) => void
}) {
  const { t } = useI18n()
  return (
    <div className="mt-1 flex flex-wrap items-center gap-1">
      <span className="text-[10px] font-bold text-gray-400">{t('admin.sso.jit_role_chips_label')}</span>
      {JIT_ROLE_SUGGESTIONS.map((role) => (
        <button
          key={role}
          type="button"
          disabled={disabled}
          onClick={() => onSelect(role)}
          className={`rounded-lg border px-1.5 py-0.5 text-[10px] font-bold transition disabled:opacity-45 ${
            value === role
              ? 'border-pastel-blue bg-pastel-blue/35 text-gray-800 dark:border-dream-neon-blue dark:text-white'
              : 'border-pastel-blue/30 bg-white text-gray-600 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'
          }`}
        >
          {role}
        </button>
      ))}
    </div>
  )
}
