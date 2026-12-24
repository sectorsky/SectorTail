// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Sign-in and token renewal for cloud backup destinations.
 * JA: クラウドのコピー先へのログインと、認証の更新を行うフック。
 */
import { useEffect, useRef, useState } from 'react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import type { TargetPatch } from '@/hooks/useStorageTargets'
import { backupDestApi } from '@/lib/api'
import { readCredentials, SECRET_MASK, type OAuthVaultClientInfo } from '@/lib/authState'
import { waitForOAuthCode } from '@/lib/oauthPopup'
import { extractErrorMessage } from '@/lib/utils'
import type { BackupStorageTarget } from '@/types'

interface Options {
  profileId: string | null
  vaultClients: OAuthVaultClientInfo[]
  patch: TargetPatch
  /** EN: Keeps the unsaved form, in case the browser opens the sign-in page in this tab. JA: ログイン画面が同じタブで開く場合に備え、入力中の内容を残す。 */
  onPersistDraft: () => void
}

const freshSecret = (value?: string) => (value && value !== SECRET_MASK ? value : undefined)

/** EN: Whether anything can be exchanged for a new token without signing in. JA: ログインし直さずに認証を更新できる情報があるか。 */
export function canRefreshOAuth(target: BackupStorageTarget, profileId: string | null): boolean {
  const credentials = readCredentials(target)
  return Boolean(credentials.oauth_token_ref || (profileId && target.has_refresh_token) || freshSecret(credentials.refresh_token))
}

export function useStorageOAuth({ profileId, vaultClients, patch, onPersistDraft }: Options) {
  const { t } = useI18n()
  const [busyId, setBusyId] = useState<string | null>(null)
  const [askingCode, setAskingCode] = useState(false)
  const resolveCodeRef = useRef<((code: string | null) => void) | null>(null)

  const answerCode = (code: string | null) => {
    setAskingCode(false)
    resolveCodeRef.current?.(code)
    resolveCodeRef.current = null
  }
  useEffect(() => () => { resolveCodeRef.current?.(null) }, [])

  const clientIdOf = (target: BackupStorageTarget) =>
    String(readCredentials(target).client_id || vaultClients.find((client) => client.provider === target.storage_type)?.client_id || '').trim()
  const savedRef = (target: BackupStorageTarget) => (profileId ? { profile_id: profileId, target_id: target.id } : {})
  const secretOf = (credentials: Record<string, any>) => {
    const secret = freshSecret(credentials.client_secret)
    return secret ? { client_secret: secret } : {}
  }

  const signIn = async (target: BackupStorageTarget) => {
    const credentials = readCredentials(target)
    const clientId = clientIdOf(target)
    if (!clientId) {
      toast.error(t('backup.destination.oauthClientIdRequired'))
      return
    }
    onPersistDraft()
    const redirectUri = credentials.redirect_uri || `${window.location.origin}/oauth/callback`
    let popup: Window | null = null
    setBusyId(target.id)
    try {
      const { data: start } = await backupDestApi.oauthStart({ type: target.storage_type, client_id: clientId, redirect_uri: redirectUri, scope: credentials.scope })
      popup = window.open(start.auth_url, 'sector-tail-oauth', 'width=640,height=720')
      if (!popup) {
        toast.error(t('backup.destination.oauthPopupBlocked'))
        return
      }
      const result = await waitForOAuthCode(start.state, popup).catch(async () => {
        const code = await new Promise<string | null>((resolve) => {
          resolveCodeRef.current = resolve
          setAskingCode(true)
        })
        return code ? { code, state: start.state as string } : null
      })
      if (!result) {
        toast(t('backup.destination.oauthManualCancelled'))
        return
      }
      const { data: token } = await backupDestApi.oauthCallback({
        type: target.storage_type,
        code: result.code,
        state: result.state,
        client_id: clientId,
        redirect_uri: redirectUri,
        ...secretOf(credentials),
        ...savedRef(target),
      })
      patch(target.id, {
        auth_state: 'authenticated',
        last_test_status: 'success',
        last_test_message: t('backup.destination.oauthAuthenticated'),
        last_test_at: new Date().toISOString(),
        has_access_token: true,
        has_client_secret: true,
        has_refresh_token: Boolean(token.has_refresh_token) || target.has_refresh_token,
      }, {
        oauth_token_ref: token.oauth_token_ref,
        expires_at: token.expires_at,
        ...(credentials.client_id ? {} : { client_id: clientId }),
      })
      onPersistDraft()
      toast.success(t('backup.destination.oauthSuccess'))
    } catch (err) {
      const message = extractErrorMessage(err, t('backup.destination.oauthFailed'), t)
      patch(target.id, { auth_state: 'error', last_test_message: message })
      toast.error(message)
    } finally {
      setBusyId(null)
      if (popup && !popup.closed) popup.close()
    }
  }

  const refresh = async (target: BackupStorageTarget) => {
    const credentials = readCredentials(target)
    const clientId = clientIdOf(target)
    if (!clientId || !canRefreshOAuth(target, profileId)) {
      toast.error(t('backup.destination.oauthRefreshMissing'))
      return
    }
    setBusyId(target.id)
    try {
      const refreshToken = freshSecret(credentials.refresh_token)
      const { data } = await backupDestApi.oauthRefresh({
        type: target.storage_type,
        ...(credentials.oauth_token_ref ? { oauth_token_ref: credentials.oauth_token_ref } : {}),
        ...(refreshToken ? { refresh_token: refreshToken } : {}),
        client_id: clientId,
        ...secretOf(credentials),
        ...savedRef(target),
      })
      patch(target.id, {
        auth_state: 'authenticated',
        has_access_token: true,
        has_refresh_token: Boolean(data.has_refresh_token) || target.has_refresh_token,
        last_test_message: t('backup.destination.tokenRefreshed'),
      }, { oauth_token_ref: data.oauth_token_ref, expires_at: data.expires_at })
      toast.success(t('backup.destination.tokenRefreshed'))
    } catch (err) {
      toast.error(extractErrorMessage(err, t('backup.destination.tokenRefreshFailed'), t))
    } finally {
      setBusyId(null)
    }
  }

  return { busyId, askingCode, answerCode, signIn, refresh }
}
