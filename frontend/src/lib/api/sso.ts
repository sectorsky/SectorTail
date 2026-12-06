// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Typed API client functions for OIDC/OAuth2 user-login SSO flows, personal linking, and admin config.
 * JA: ユーザーログイン用 OIDC/OAuth2 SSO フロー・個人アカウント連携・管理者設定向け型付き API クライアント。
 */

import api from '@/lib/api'
import { withReauth } from '@/lib/reauth'

export type SsoPreset = 'oidc' | 'google' | 'github' | 'discord'

export interface SsoPublicProvider {
  slug: string
  display_name: string
  preset: SsoPreset
}

export interface SsoLinkItem {
  id: string
  provider_id: string
  provider_slug: string
  provider_name: string
  preset: SsoPreset
  subject: string
  provider_username: string
  provider_email: string
  linked_at: string
  last_login_at: string | null
}

export interface SsoAvailableProvider {
  slug: string
  display_name: string
  preset: SsoPreset
  linked: boolean
  link: SsoLinkItem | null
}

export interface SsoMyLinksResponse {
  providers: SsoAvailableProvider[]
  links: SsoLinkItem[]
}

export interface SsoAdminProvider {
  id: string
  slug: string
  display_name: string
  preset: SsoPreset
  enabled: boolean
  issuer_url: string
  authorization_endpoint: string
  token_endpoint: string
  userinfo_endpoint: string
  jwks_uri: string
  client_id: string
  has_client_secret: boolean
  scopes: string
  pkce_required: boolean
  jit_enabled: boolean
  jit_default_role: string
  jit_require_approval: boolean
  trust_idp_mfa: boolean
  allow_private_idp_hosts: boolean
  display_order: number
  created_at: string
  updated_at: string
}

export interface SsoProviderPayload {
  slug?: string
  display_name: string
  preset: SsoPreset
  enabled: boolean
  issuer_url: string
  authorization_endpoint: string
  token_endpoint: string
  userinfo_endpoint: string
  jwks_uri: string
  client_id: string
  client_secret?: string
  scopes: string
  pkce_required: boolean
  jit_enabled: boolean
  jit_default_role: string
  jit_require_approval: boolean
  trust_idp_mfa: boolean
  allow_private_idp_hosts: boolean
  display_order: number
}

export const ssoApi = {
  listPublicProviders: () =>
    api.get<SsoPublicProvider[]>('/auth/sso/providers', { skipErrorLog: true }),
  authorize: (
    slug: string,
    payload: { redirect_uri: string; mode: 'login' | 'link'; next_path?: string },
  ) => api.post<{ authorize_url: string; state: string }>(`/auth/sso/${slug}/authorize`, payload),
  exchange: (code: string, state: string) =>
    api.post<Record<string, any>>('/auth/sso/exchange', { code, state }),
  getMyLinks: () => api.get<SsoMyLinksResponse>('/security/sso/links'),
  unlink: (linkId: string) => withReauth(() => api.delete(`/security/sso/links/${linkId}`)),
  discover: (issuer_url: string, allow_private_idp_hosts = false) =>
    api.post<{
      issuer_url: string
      authorization_endpoint: string
      token_endpoint: string
      userinfo_endpoint: string
      jwks_uri: string
    }>('/admin/sso/discover', { issuer_url, allow_private_idp_hosts }),
  listAdminProviders: () => api.get<SsoAdminProvider[]>('/admin/sso/providers'),
  createProvider: (payload: SsoProviderPayload) =>
    withReauth(() => api.post<SsoAdminProvider>('/admin/sso/providers', payload)),
  updateProvider: (id: string, payload: Partial<SsoProviderPayload>) =>
    withReauth(() => api.put<SsoAdminProvider>(`/admin/sso/providers/${id}`, payload)),
  deleteProvider: (id: string) =>
    withReauth(() => api.delete(`/admin/sso/providers/${id}`)),
}
