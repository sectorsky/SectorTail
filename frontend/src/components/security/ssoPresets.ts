// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Public endpoints and starting values of the sign-in services.
 * JA: ログインに使える外部サービスの、公開されているエンドポイントと初期値。
 */
import type { SsoPreset, SsoProviderPayload } from '@/lib/api/sso'

type EndpointFields = Pick<SsoProviderPayload, 'issuer_url' | 'authorization_endpoint' | 'token_endpoint' | 'userinfo_endpoint' | 'jwks_uri' | 'scopes'>

export const SSO_SERVICE_NAMES: Record<SsoPreset, string> = { google: 'Google', github: 'GitHub', discord: 'Discord', oidc: 'OpenID Connect' }

export const SSO_DEFAULTS: Record<SsoPreset, EndpointFields> = {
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
  oidc: { issuer_url: '', authorization_endpoint: '', token_endpoint: '', userinfo_endpoint: '', jwks_uri: '', scopes: 'openid profile email' },
}

/** EN: Shape of the issuer URL for common self-hosted services. JA: よく使われるサービスの、Issuer URL の形。 */
export const OIDC_EXAMPLES = [
  { slug: 'authentik', name: 'Authentik', issuerUrl: 'https://auth.example.com/application/o/sectortail/' },
  { slug: 'keycloak', name: 'Keycloak', issuerUrl: 'https://keycloak.example.com/realms/master' },
  { slug: 'entra-id', name: 'Microsoft Entra ID', issuerUrl: 'https://login.microsoftonline.com/<tenant-id>/v2.0' },
] as const

/** EN: Identifier made from a name, within the rules of the API. JA: 名前から作る、API の規則に合う識別子。 */
export function slugFromName(name: string): string {
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 64)
  return slug.length >= 2 ? slug : 'sso'
}
