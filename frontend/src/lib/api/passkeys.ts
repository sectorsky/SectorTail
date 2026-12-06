// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Typed API client functions for Passkeys / WebAuthn authentication, personal keys, and admin RP config.
 * JA: Passkeys / WebAuthn 認証・個人キー管理・管理者 RP 設定向け型付き API クライアント。
 */

import api from '@/lib/api'
import { withReauth } from '@/lib/reauth'
import type { WebAuthnAssertionResult, WebAuthnRegistrationResult } from '@/lib/webauthnClient'

export interface PasskeyItem {
  id: string
  label: string
  cose_alg: number
  aaguid: string
  backup_eligible: boolean
  backup_state: boolean
  transports: string[]
  created_at: string
  last_used_at: string | null
}

export interface WebAuthnSettings {
  rp_id: string
  rp_name: string
  origins: string
  require_uv: boolean
  effective_rp_id: string
  effective_rp_name: string
  effective_origins: string[]
}

export const passkeysApi = {
  loginOptions: () =>
    api.post<{ challenge_id: string; options: Record<string, any> }>('/auth/passkeys/login/options'),
  loginVerify: (challenge_id: string, credential: WebAuthnAssertionResult) =>
    api.post('/auth/passkeys/login/verify', { challenge_id, credential }),
  mfaOptions: (token: string) =>
    api.post<{ challenge_id: string; options: Record<string, any> }>('/auth/passkeys/mfa/options', { token }),
  mfaVerify: (token: string, challenge_id: string, credential: WebAuthnAssertionResult) =>
    api.post('/auth/passkeys/mfa/verify', { token, challenge_id, credential }),
  listMine: () => api.get<PasskeyItem[]>('/security/passkeys'),
  registerOptions: () =>
    api.post<{ challenge_id: string; options: Record<string, any> }>('/security/passkeys/register/options'),
  registerVerify: (
    challenge_id: string,
    label: string,
    credential: WebAuthnRegistrationResult,
  ) =>
    api.post<PasskeyItem>('/security/passkeys/register/verify', {
      challenge_id,
      label,
      ...credential,
    }),
  rename: (id: string, label: string) =>
    api.patch<PasskeyItem>(`/security/passkeys/${id}`, { label }),
  remove: (id: string) =>
    withReauth(() => api.delete(`/security/passkeys/${id}`)),
  reauthOptions: () =>
    api.post<{ challenge_id: string; options: Record<string, any> }>('/security/passkeys/reauth/options'),
  reauthVerify: (challenge_id: string, credential: WebAuthnAssertionResult) =>
    api.post<{ reauth_token: string; expires_in: number }>('/security/passkeys/reauth/verify', {
      challenge_id,
      credential,
    }),
  getAdminSettings: () => api.get<WebAuthnSettings>('/security/webauthn/settings'),
  updateAdminSettings: (payload: {
    rp_id: string
    rp_name: string
    origins: string
    require_uv: boolean
  }) => withReauth(() => api.put<WebAuthnSettings>('/security/webauthn/settings', payload)),
}
