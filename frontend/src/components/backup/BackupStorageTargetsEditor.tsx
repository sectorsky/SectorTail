'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editor component managing remote storage destinations and credentials for backup profiles.
 * JA: バックアッププロファイルの保存先ターゲットおよび認証情報を管理するエディタコンポーネント。
 */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowDown,
  ArrowUp,
  Cloud,
  FolderOpen,
  KeyRound,
  Plus,
  RefreshCw,
  Trash2,
  Upload,
  Wifi,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { v4 as uuidv4 } from 'uuid'

import {
  BackupDestinationAuthState,
  BackupStorageTarget,
  BackupStorageType,
} from '@/types'
import { backupApi, backupDestApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage, translateI18nText } from '@/lib/utils'
import ConfirmActionModal from '@/components/ConfirmActionModal'
import AuthStateBadge, {
  ConnectionResultBadge,
} from '@/components/backup/destination/AuthStateBadge'
import {
  ALL_STORAGE_TYPES,
  DestinationForm,
  INPUT,
  useStorageTypeLabel,
} from '@/components/backup/destination/DestinationForms'
import DestinationBrowserModal from '@/components/backup/destination/DestinationBrowserModal'
import {
  type OAuthVaultClientInfo,
  SECRET_MASK,
  canBrowseDestination,
  deriveAuthState,
  isOAuthType,
  isSecretPresent,
  nextActionHintKey,
  readCredentials,
} from '@/lib/authState'

interface Props {
  value: BackupStorageTarget[]
  onChange: (targets: BackupStorageTarget[]) => void
  /**
   * EN: Server and profile IDs supplied for persisted profiles.
   * JA: 保存済みプロファイルの場合に渡されるサーバーおよびプロファイル ID。
   */
  serverId?: string
  profileId?: string | null
  /**
   * EN: Callback to persist draft form state into sessionStorage before OAuth redirection.
   * JA: OAuth 遷移前に現在のフォーム状態を sessionStorage に一時退避するコールバック。
   */
  onPersistDraftBeforeOAuth?: () => void
  /**
   * EN: Callback invoked immediately after OAuth authorization completes.
   * JA: OAuth 認証完了直後に呼び出されるコールバック。
   */
  onOAuthCompleted?: () => void
}

function parseCredentials(target: BackupStorageTarget): Record<string, any> {
  return readCredentials(target)
}

function emptyTarget(index: number): BackupStorageTarget {
  return {
    id: uuidv4(),
    name: `target-${index + 1}`,
    storage_type: 'google_drive',
    remote_path: '',
    root_path_or_id: '',
    priority: index + 1,
    is_enabled: true,
    credentials: {},
    credentials_json: JSON.stringify({}),
    auth_state: 'not_configured',
    last_test_status: 'unknown',
  }
}

// EN: Shared localStorage fallback channel key synchronized with oauth/callback page.
// JA: oauth/callback ページと共有する localStorage ブリッジキー。
const OAUTH_RESULT_BRIDGE_KEY = 'sector-tail:oauth-result-bridge'

function waitForOAuthMessage(
  expectedState: string,
  popup: Window | null,
  timeoutMs = 5 * 60 * 1000,
): Promise<{ code: string; state: string }> {
  return new Promise((resolve, reject) => {
    if (typeof window === 'undefined') {
      reject(new Error('window is not available'))
      return
    }
    let settled = false
    const cleanup = () => {
      window.removeEventListener('message', onMessage)
      window.removeEventListener('storage', onStorage)
      window.clearInterval(popupTimer)
      window.clearInterval(bridgePoll)
      window.clearTimeout(timeoutTimer)
    }
    const accept = (data: any) => {
      if (settled) return
      if (data?.type === 'error') {
        settled = true
        cleanup()
        reject(new Error(data.error_description || data.error || 'OAuth failed'))
        return
      }
      if (typeof data?.code !== 'string' || !data.code) return
      if (expectedState && data.state !== expectedState) return
      settled = true
      cleanup()
      resolve({ code: data.code, state: data.state || expectedState })
    }
    const onMessage = (event: MessageEvent) => {
      if (event.origin !== window.location.origin) return
      const data = event.data
      if (!data || typeof data !== 'object') return
      if (data.source !== 'sector-tail-oauth') return
      accept(data)
    }
    // EN: Fallback listener consuming OAuth callback bridge payloads from localStorage when postMessage is unavailable.
    // JA: postMessage が届かない場合でも oauth/callback が書き込んだ localStorage 結果をポーリングと storage イベントで回収する。
    const consumeBridge = () => {
      try {
        const raw = window.localStorage.getItem(OAUTH_RESULT_BRIDGE_KEY)
        if (!raw) return
        const data = JSON.parse(raw)
        if (!data || data.source !== 'sector-tail-oauth') return
        // 限定的に TTL 5 分 (古い関係ないデータを誤取りしない)
        const ts = Number(data.ts || 0)
        if (ts && Date.now() - ts > 5 * 60 * 1000) {
          window.localStorage.removeItem(OAUTH_RESULT_BRIDGE_KEY)
          return
        }
        if (expectedState && data.state !== expectedState) return
        window.localStorage.removeItem(OAUTH_RESULT_BRIDGE_KEY)
        accept(data)
      } catch {
        /* noop */
      }
    }
    const onStorage = (ev: StorageEvent) => {
      if (ev.key !== OAUTH_RESULT_BRIDGE_KEY) return
      consumeBridge()
    }
    const popupTimer = window.setInterval(() => {
      if (popup && popup.closed && !settled) {
        // EN: Inspect the localStorage bridge once before treating popup closure as user cancellation.
        // JA: ポップアップ閉鎖時はキャンセル扱いとする前に localStorage ブリッジ結果の有無を 1 回確認する。
        consumeBridge()
        if (settled) return
        settled = true
        cleanup()
        reject(new Error('popup closed'))
      }
    }, 700)
    const bridgePoll = window.setInterval(consumeBridge, 1000)
    const timeoutTimer = window.setTimeout(() => {
      if (!settled) {
        settled = true
        cleanup()
        reject(new Error('timeout'))
      }
    }, timeoutMs)
    window.addEventListener('message', onMessage)
    window.addEventListener('storage', onStorage)
    // 古い bridge データがすでに書かれているケースも拾う
    consumeBridge()
  })
}

export default function BackupStorageTargetsEditor({
  value,
  onChange,
  serverId,
  profileId,
  onPersistDraftBeforeOAuth,
  onOAuthCompleted,
}: Props) {
  const { t } = useI18n()
  const storageTypeLabel = useStorageTypeLabel()
  const [browserFor, setBrowserFor] = useState<BackupStorageTarget | null>(null)
  const [testingId, setTestingId] = useState<string | null>(null)
  const [oauthingId, setOauthingId] = useState<string | null>(null)
  const [uploadingId, setUploadingId] = useState<string | null>(null)
  const [vaultClients, setVaultClients] = useState<OAuthVaultClientInfo[]>([])
  const [oauthPromptOpen, setOauthPromptOpen] = useState(false)
  const oauthManualResolveRef = useRef<((code: string | null) => void) | null>(null)

  useEffect(() => {
    return () => {
      oauthManualResolveRef.current?.(null)
      oauthManualResolveRef.current = null
    }
  }, [])

  const requestManualOAuthCode = () =>
    new Promise<string | null>((resolve) => {
      oauthManualResolveRef.current = resolve
      setOauthPromptOpen(true)
    })

  useEffect(() => {
    if (!serverId) return
    let cancelled = false
    backupApi
      .listOAuthClients(serverId)
      .then((res) => {
        if (!cancelled) {
          setVaultClients((res.data?.clients || []) as OAuthVaultClientInfo[])
        }
      })
      .catch(() => {
        if (!cancelled) setVaultClients([])
      })
    return () => {
      cancelled = true
    }
  }, [serverId])

  const sorted = useMemo(
    () =>
      [...value]
        .map((target) => {
          const credentials = parseCredentials(target)
          const derived = deriveAuthState(
            target.storage_type,
            credentials,
            target.auth_state,
            target.remote_path || target.root_path_or_id || '',
            target,
            vaultClients,
          )
          return {
            ...target,
            credentials,
            auth_state: derived,
          }
        })
        .sort((a, b) => a.priority - b.priority || a.name.localeCompare(b.name)),
    [value, vaultClients],
  )

  const commit = useCallback(
    (next: BackupStorageTarget[]) => {
      const normalized = next
        .slice()
        .sort((a, b) => a.priority - b.priority || a.name.localeCompare(b.name))
        .map((target, index) => ({
          ...target,
          priority: index + 1,
          credentials_json: JSON.stringify(target.credentials || {}),
        }))
      onChange(normalized)
    },
    [onChange],
  )

  const applyTargetPatch = useCallback(
    (id: string, targetPatch: Partial<BackupStorageTarget> = {}, credsPatch?: Record<string, any>) => {
      const next = value.map((target) => {
        if (target.id !== id) return target
        let creds = parseCredentials(target)
        let credsJson = target.credentials_json
        if (credsPatch && Object.keys(credsPatch).length > 0) {
          creds = { ...creds, ...credsPatch }
          credsJson = JSON.stringify(creds)
        }
        return {
          ...target,
          ...targetPatch,
          credentials: creds,
          credentials_json: credsJson,
        }
      })
      commit(next)
    },
    [value, commit],
  )

  const add = () => commit([...value, emptyTarget(value.length)])
  const remove = (id: string) => commit(value.filter((target) => target.id !== id))

  const move = (id: string, delta: -1 | 1) => {
    const list = [...sorted]
    const index = list.findIndex((target) => target.id === id)
    if (index < 0) return
    const swap = index + delta
    if (swap < 0 || swap >= list.length) return
    const a = list[index]
    const b = list[swap]
    ;[a.priority, b.priority] = [b.priority, a.priority]
    const reordered = list
      .slice()
      .sort((x, y) => x.priority - y.priority || x.name.localeCompare(y.name))
    commit(list)
    if (serverId && profileId) {
      void backupDestApi
        .reorder(serverId, profileId, reordered.map((item) => item.id))
        .catch(() => {
          /* EN: Unsaved destinations commit order upon profile save. JA: 未保存のターゲット順はプロファイル保存時に確定する。 */
        })
    }
  }

  const testConnection = async (target: BackupStorageTarget) => {
    setTestingId(target.id)
    try {
      const parsedCreds = parseCredentials(target)
      const hasMaskedSecret = Object.values(parsedCreds).some((val) => val === SECRET_MASK)
      const hasNewOAuthRef = Boolean(parsedCreds.oauth_token_ref)
      const sendCreds = stripMaskedSecrets(parsedCreds)
      let res: any
      if (
        serverId &&
        profileId &&
        !hasNewOAuthRef &&
        (hasMaskedSecret || target.storage_type === 'local' || Object.keys(sendCreds).length === 0)
      ) {
        try {
          res = await backupDestApi.testSaved(serverId, profileId, target.id)
        } catch (savedErr: any) {
          if (savedErr?.response?.status !== 404) throw savedErr
          res = await backupDestApi.testConnection({
            type: target.storage_type,
            credentials: sendCreds,
            remote_path: target.remote_path || target.root_path_or_id || '',
          })
        }
      } else {
        res = await backupDestApi.testConnection({
          type: target.storage_type,
          credentials: sendCreds,
          remote_path: target.remote_path || target.root_path_or_id || '',
        })
      }
      const payload = res.data as {
        success: boolean
        message: string
        auth_state?: BackupDestinationAuthState
      }
      const localizedMsg = translateI18nText(payload.message, t)
      applyTargetPatch(target.id, {
        auth_state: payload.auth_state || (payload.success ? 'authenticated' : 'error'),
        last_test_status: payload.success ? 'success' : 'failure',
        last_test_message: localizedMsg,
        last_test_at: new Date().toISOString(),
      })
      if (payload.success) {
        toast.success(t('backup.destination.connectOk', { message: localizedMsg }))
      } else {
        toast.error(t('backup.destination.connectFail', { message: localizedMsg }))
      }
    } catch (exc: any) {
      const msg = extractErrorMessage(exc, t('backup.destination.testFailed'), t)
      applyTargetPatch(target.id, {
        auth_state: 'error',
        last_test_status: 'failure',
        last_test_message: msg,
      })
      toast.error(msg)
    } finally {
      setTestingId(null)
    }
  }

  const handleTestUpload = async (target: BackupStorageTarget, file: File | undefined) => {
    if (!file || !serverId || !profileId) return
    setUploadingId(target.id)
    try {
      await backupDestApi.uploadTo(serverId, profileId, target.id, file)
      toast.success(t('backup.destination.uploadTestOk'))
    } catch (exc: any) {
      const msg = extractErrorMessage(exc, t('backup.destination.testFailed'), t)
      toast.error(t('backup.destination.uploadTestFail', { message: msg }))
    } finally {
      setUploadingId(null)
    }
  }

  const startOAuth = async (target: BackupStorageTarget) => {
    const creds = parseCredentials(target)
    const vaultMatch = vaultClients.find((c) => c.provider === target.storage_type)
    const effectiveClientId = (creds.client_id || vaultMatch?.client_id || '').trim()
    if (!effectiveClientId) {
      toast.error(t('backup.destination.oauthClientIdRequired'))
      return
    }
    // EN: Persist unsaved form draft before launching OAuth popup in case popup blockers force same-tab redirect.
    // JA: ポップアップブロックや同一タブ遷移時に備え、OAuth 開始前に編集中フォームを退避する。
    try {
      onPersistDraftBeforeOAuth?.()
    } catch {
      /* noop */
    }

    const redirect_uri = creds.redirect_uri || window.location.origin + '/oauth/callback'
    setOauthingId(target.id)
    let popup: Window | null = null
    try {
      const start = await backupDestApi.oauthStart({
        type: target.storage_type,
        client_id: effectiveClientId,
        redirect_uri,
        scope: creds.scope,
      })
      const { auth_url, state } = start.data as { auth_url: string; state: string }

      popup = window.open(auth_url, 'sector-tail-oauth', 'width=640,height=720')
      if (!popup) {
        toast.error(t('backup.destination.oauthPopupBlocked'))
        return
      }

      let code = ''
      let receivedState = state
      try {
        const result = await waitForOAuthMessage(state, popup)
        code = result.code
        receivedState = result.state
      } catch {
        const manual = (await requestManualOAuthCode()) || ''
        if (!manual) {
          toast(t('backup.destination.oauthManualCancelled'))
          return
        }
        code = manual
      }

      const token = await backupDestApi.oauthCallback({
        type: target.storage_type,
        code,
        state: receivedState,
        client_id: effectiveClientId,
        redirect_uri,
        ...(creds.client_secret && creds.client_secret !== SECRET_MASK
          ? { client_secret: creds.client_secret }
          : {}),
        ...(profileId ? { profile_id: profileId, target_id: target.id } : {}),
      })
      const payload = token.data as {
        oauth_token_ref: string
        has_refresh_token?: boolean
        expires_at?: number
      }

      const credsPatch: Record<string, any> = {
        oauth_token_ref: payload.oauth_token_ref,
        expires_at: payload.expires_at,
        ...(creds.client_id ? {} : { client_id: effectiveClientId }),
      }
      applyTargetPatch(
        target.id,
        {
          auth_state: 'authenticated',
          last_test_status: 'success',
          last_test_message: t('backup.destination.oauthAuthenticated'),
          last_test_at: new Date().toISOString(),
          has_access_token: true,
          has_client_secret: true,
          has_refresh_token: Boolean(payload.has_refresh_token) || target.has_refresh_token,
        },
        credsPatch,
      )
      // EN: Notify parent modal on OAuth completion so backdrop clicks are guarded and draft state is updated.
      // JA: OAuth 完了を親モーダルへ通知し、保護ガード有効化とドラフト再保存を行う。
      try {
        onOAuthCompleted?.()
      } catch {
        /* noop */
      }
      toast.success(t('backup.destination.oauthSuccess'))
    } catch (exc: any) {
      const msg = extractErrorMessage(exc, t('backup.destination.oauthFailed'), t)
      applyTargetPatch(target.id, { auth_state: 'error', last_test_message: msg })
      toast.error(msg)
    } finally {
      setOauthingId(null)
      if (popup && !popup.closed) {
        try {
          popup.close()
        } catch {
          /* noop */
        }
      }
    }
  }

  const refreshOAuth = async (target: BackupStorageTarget) => {
    const creds = parseCredentials(target)
    const vaultMatch = vaultClients.find((c) => c.provider === target.storage_type)
    const effectiveClientId = (creds.client_id || vaultMatch?.client_id || '').trim()
    const hasRefreshCapability =
      Boolean(creds.oauth_token_ref) ||
      Boolean(profileId && target.has_refresh_token) ||
      Boolean(creds.refresh_token && creds.refresh_token !== SECRET_MASK)
    if (!hasRefreshCapability || !effectiveClientId) {
      toast.error(t('backup.destination.oauthRefreshMissing'))
      return
    }
    setOauthingId(target.id)
    try {
      const res = await backupDestApi.oauthRefresh({
        type: target.storage_type,
        ...(creds.oauth_token_ref ? { oauth_token_ref: creds.oauth_token_ref } : {}),
        ...(creds.refresh_token && creds.refresh_token !== SECRET_MASK
          ? { refresh_token: creds.refresh_token }
          : {}),
        client_id: effectiveClientId,
        ...(creds.client_secret && creds.client_secret !== SECRET_MASK
          ? { client_secret: creds.client_secret }
          : {}),
        ...(profileId ? { profile_id: profileId, target_id: target.id } : {}),
      })
      const payload = res.data as {
        oauth_token_ref: string
        has_refresh_token?: boolean
        expires_at?: number
      }
      const refreshPatch: Record<string, any> = {
        oauth_token_ref: payload.oauth_token_ref,
        expires_at: payload.expires_at,
      }
      applyTargetPatch(
        target.id,
        {
          auth_state: 'authenticated',
          has_access_token: true,
          has_refresh_token: Boolean(payload.has_refresh_token) || target.has_refresh_token,
          last_test_message: t('backup.destination.tokenRefreshed'),
        },
        refreshPatch,
      )
      toast.success(t('backup.destination.tokenRefreshed'))
    } catch (exc: any) {
      toast.error(extractErrorMessage(exc, t('backup.destination.tokenRefreshFailed'), t))
    } finally {
      setOauthingId(null)
    }
  }

  const openFolderPicker = (target: BackupStorageTarget) => {
    const creds = parseCredentials(target)
    if (!canBrowseDestination(target.storage_type, creds, target)) {
      if (isOAuthType(target.storage_type)) {
        toast.error(t('backup.destination.authOauthFirst'))
      } else {
        toast.error(t('backup.destination.authInputsFirst'))
      }
      return
    }
    setBrowserFor(target)
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between rounded-[28px] border border-pastel-blue/30 bg-white/60 px-4 py-3 dark:border-dream-border dark:bg-dream-surface/70">
        <div>
          <p className="text-sm font-black text-gray-700 dark:text-white">{t('backup.storage_targets')}</p>
          <p className="text-xs text-gray-400">{t('backup.storage_targets_hint')}</p>
        </div>
        <button
          type="button"
          onClick={add}
          className="btn-puffy px-4 py-2 text-sm font-bold text-gray-700"
        >
          <Plus size={14} className="mr-1 inline" />
          {t('backup.add_storage_target')}
        </button>
      </div>

      {sorted.map((target, index) => {
        const creds = target.credentials || {}
        const hintKey = nextActionHintKey(target.storage_type, target.auth_state as BackupDestinationAuthState)
        const hint = t(hintKey)
        const cannotBrowse = !canBrowseDestination(target.storage_type, creds, target)
        const oauth = isOAuthType(target.storage_type)
        // EN: Require an unmasked refresh_token for token refresh button visibility while metadata tracks saved state.
        // JA: リフレッシュ操作可否は未マスクの実 refresh_token の有無で判定する。
        const hasRefreshToken = isSecretPresent(creds.refresh_token) && creds.refresh_token !== SECRET_MASK
        const showActionRow = target.storage_type !== 'local'
        return (
          <div
            key={target.id}
            className="space-y-3 rounded-[28px] border border-pastel-pink/30 bg-gradient-to-br from-white to-pastel-pink/10 p-4 dark:border-dream-border dark:from-dream-surface dark:to-dream-bg"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2 text-sm font-black text-gray-700 dark:text-white">
                <Cloud size={16} className="text-pink-400" />
                <span>{target.name || t('backup.storage_target')}</span>
                <span className="rounded-full bg-pastel-blue/30 px-2 py-0.5 text-[10px] font-black text-gray-500 dark:bg-dream-bg dark:text-gray-200">
                  {storageTypeLabel(target.storage_type)}
                </span>
                <AuthStateBadge state={target.auth_state} />
                <ConnectionResultBadge
                  status={target.last_test_status}
                  message={translateI18nText(target.last_test_message, t)}
                />
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => move(target.id, -1)}
                  disabled={index === 0}
                  className="rounded-2xl p-2 text-gray-500 transition hover:bg-pastel-blue/20 disabled:opacity-30 dark:hover:bg-dream-bg"
                  title={t('backup.destination.priorityUpTitle')}
                >
                  <ArrowUp size={16} />
                </button>
                <button
                  type="button"
                  onClick={() => move(target.id, 1)}
                  disabled={index === sorted.length - 1}
                  className="rounded-2xl p-2 text-gray-500 transition hover:bg-pastel-blue/20 disabled:opacity-30 dark:hover:bg-dream-bg"
                  title={t('backup.destination.priorityDownTitle')}
                >
                  <ArrowDown size={16} />
                </button>
                <button
                  type="button"
                  onClick={() => remove(target.id)}
                  className="rounded-2xl p-2 text-red-400 transition hover:bg-red-50 dark:hover:bg-red-500/10"
                  title={t('backup.destination.removeTitle')}
                >
                  <Trash2 size={16} />
                </button>
              </div>
            </div>

            <div className="grid gap-3 md:grid-cols-3">
              <label className="block md:col-span-1">
                <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.destination.displayName')}</span>
                <input
                  value={target.name}
                  onChange={(ev) => applyTargetPatch(target.id, { name: ev.target.value })}
                  className={INPUT}
                  placeholder={t('backup.storage_name_placeholder')}
                />
              </label>
              <label className="block md:col-span-1">
                <span className="mb-1 block text-xs font-bold text-gray-500">{t('backup.destination.typeLabel')}</span>
                <select
                  value={target.storage_type}
                  onChange={(ev) =>
                    applyTargetPatch(target.id, {
                      storage_type: ev.target.value as BackupStorageType,
                      auth_state: 'not_configured',
                      last_test_status: 'unknown',
                      last_test_message: '',
                    })
                  }
                  className={INPUT}
                >
                  {ALL_STORAGE_TYPES.map((item) => (
                    <option key={item} value={item}>
                      {storageTypeLabel(item)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block md:col-span-1">
                <span className="mb-1 block text-xs font-bold text-gray-500">
                  {t('backup.destination.priorityLabel')}
                </span>
                <input
                  type="number"
                  min={1}
                  value={target.priority}
                  onChange={(ev) =>
                    applyTargetPatch(target.id, { priority: Number(ev.target.value) })
                  }
                  className={INPUT}
                />
              </label>
            </div>

            <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
              <input
                type="checkbox"
                checked={target.is_enabled}
                onChange={(ev) =>
                  applyTargetPatch(target.id, { is_enabled: ev.target.checked })
                }
                className="h-4 w-4 accent-pink-500"
              />
              {t('backup.storage_enabled')}
            </label>

            <DestinationForm
              type={target.storage_type}
              credentials={creds}
              onCredentialsChange={(patch) => applyTargetPatch(target.id, {}, patch)}
              remotePath={target.remote_path || target.root_path_or_id || ''}
              rootDisplayPath={target.root_display_path || ''}
              onRemotePathChange={(p) =>
                applyTargetPatch(
                  target.id,
                  { remote_path: p, root_path_or_id: p },
                  target.storage_type === 'google_drive' || target.storage_type === 'onedrive'
                    ? { folder_id: '' }
                    : undefined,
                )
              }
              onRootBrowseRequest={() => openFolderPicker(target)}
              authState={target.auth_state as BackupDestinationAuthState}
              authHint={hint}
              vaultClient={vaultClients.find((c) => c.provider === target.storage_type) ?? null}
              busy={testingId === target.id || oauthingId === target.id}
            />

            {/* EN: Saved credential metadata banner. JA: 保存済みクレデンシャルのメタデータバナー。 */}
            {(target.has_access_token || target.has_refresh_token || target.has_client_secret) && (
              <div className="rounded-2xl border border-pastel-blue/40 bg-pastel-blue/10 px-3 py-2 text-[11px] text-gray-600 dark:border-dream-border dark:bg-dream-bg/40 dark:text-gray-300">
                {t('backup.destination.credentialsKept')}
                {' · '}
                {target.has_client_secret ? t('backup.destination.savedClientSecret') : null}
                {target.has_client_secret && (target.has_access_token || target.has_refresh_token) ? ' · ' : ''}
                {target.has_access_token ? t('backup.destination.savedAccessToken') : null}
                {target.has_access_token && target.has_refresh_token ? ' · ' : ''}
                {target.has_refresh_token ? t('backup.destination.savedRefreshToken') : null}
              </div>
            )}

            {showActionRow && (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                {oauth ? (
                  <>
                    <button
                      key={`oauth-login-${target.id}`}
                      type="button"
                      onClick={() => startOAuth(target)}
                      disabled={oauthingId === target.id}
                      className="inline-flex items-center gap-1 rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2 text-xs font-black text-gray-700 shadow-btn disabled:opacity-40"
                    >
                      <KeyRound size={14} />
                      {target.auth_state === 'authenticated'
                        ? t('googleDrive.button.reLogin')
                        : t('googleDrive.button.oauthLogin')}
                    </button>
                    {hasRefreshToken && (
                      <button
                        key={`oauth-refresh-${target.id}`}
                        type="button"
                        onClick={() => refreshOAuth(target)}
                        disabled={oauthingId === target.id}
                        className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-black text-gray-700 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
                      >
                        <RefreshCw size={14} />
                        {t('googleDrive.button.refreshToken')}
                      </button>
                    )}
                    <button
                      key={`folder-select-${target.id}`}
                      type="button"
                      onClick={() => openFolderPicker(target)}
                      disabled={cannotBrowse}
                      title={cannotBrowse ? hint : t('googleDrive.button.folderSelect')}
                      className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-black text-gray-700 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
                    >
                      <FolderOpen size={14} />
                      {t('googleDrive.button.folderSelect')}
                    </button>
                  </>
                ) : (
                  <>
                    <button
                      key={`test-${target.id}`}
                      type="button"
                      onClick={() => testConnection(target)}
                      disabled={testingId === target.id}
                      className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-black text-gray-700 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
                    >
                      <Wifi size={14} />
                      {testingId === target.id
                        ? t('backup.destination.testing')
                        : t('googleDrive.button.testConnection')}
                    </button>
                    <button
                      key={`folder-select-${target.id}`}
                      type="button"
                      onClick={() => openFolderPicker(target)}
                      disabled={cannotBrowse}
                      title={cannotBrowse ? hint : t('googleDrive.button.folderSelect')}
                      className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-black text-gray-700 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
                    >
                      <FolderOpen size={14} />
                      {t('googleDrive.button.folderSelect')}
                    </button>
                  </>
                )}

                {serverId && profileId && target.auth_state === 'authenticated' && (
                  <label className="inline-flex cursor-pointer items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-black text-gray-700 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100">
                    <Upload size={14} />
                    {uploadingId === target.id ? t('common.loading') : t('backup.destination.uploadTest')}
                    <input
                      type="file"
                      className="hidden"
                      disabled={uploadingId === target.id}
                      onChange={(e) => {
                        const file = e.target.files?.[0]
                        e.target.value = ''
                        void handleTestUpload(target, file)
                      }}
                    />
                  </label>
                )}

                {target.last_test_message && (
                  <span className="ml-auto max-w-xs truncate text-[11px] text-gray-400">
                    {translateI18nText(target.last_test_message, t)}
                  </span>
                )}
              </div>
            )}
          </div>
        )
      })}

      {sorted.length === 0 && (
        <div className="rounded-[28px] border-2 border-dashed border-pastel-blue/30 px-4 py-10 text-center text-sm text-gray-400 dark:border-dream-border">
          {t('backup.storage_targets_empty')}
        </div>
      )}

      {browserFor && (
        <DestinationBrowserModal
          open={!!browserFor}
          onClose={() => setBrowserFor(null)}
          storageType={browserFor.storage_type}
          credentials={parseCredentials(browserFor)}
          initialPath={browserFor.remote_path || browserFor.root_path_or_id || ''}
          title={`${storageTypeLabel(browserFor.storage_type)} — ${t('backup.destination.browserTitle')}`}
          // EN: Browse saved profile targets via DB-stored credentials (browseSaved) so masked secrets avoid client exposure.
          // JA: 保存済みターゲットではサーバー保持資格情報経由 (browseSaved) でブラウズし、マスク済みシークレットの送信を回避する。
          serverId={serverId}
          profileId={profileId || undefined}
          targetId={browserFor.id}
          target={browserFor}
          onConfirm={(path, displayPath) => {
            // EN: Persist human-readable displayPath alongside backend root path identifier.
            // JA: バックエンド識別子と合わせて表示用ルートパス (root_display_path) を保存する。
            applyTargetPatch(
              browserFor.id,
              {
                remote_path: path,
                root_path_or_id: path,
                root_display_path: displayPath || '',
              },
              browserFor.storage_type === 'google_drive' || browserFor.storage_type === 'onedrive'
                ? { folder_id: '' }
                : undefined,
            )
            if (serverId && profileId) {
              void backupDestApi
                .selectRoot(serverId, profileId, browserFor.id, {
                  remote_path: path,
                  display_path: displayPath || '',
                })
                .catch(() => {
                  /* EN: Unsaved target persists root upon profile submission. JA: 未保存ターゲットはプロファイル保存時にルート反映。 */
                })
            }
            toast.success(t('backup.destination.rootUpdated'))
          }}
        />
      )}

      <ConfirmActionModal
        open={oauthPromptOpen}
        title={t('backup.destination.oauthBtn')}
        description={t('backup.destination.oauthManualPrompt')}
        confirmLabel={t('common.confirm')}
        tone="info"
        zIndexClass="z-[60]"
        inputConfig={{
          label: t('backup.destination.oauthManualPrompt'),
          placeholder: t('backup.destination.oauthManualPlaceholder'),
          required: true,
          maxLength: 2048,
        }}
        onConfirm={(val) => {
          setOauthPromptOpen(false)
          const resolve = oauthManualResolveRef.current
          oauthManualResolveRef.current = null
          resolve?.((val || '').trim() || null)
        }}
        onCancel={() => {
          setOauthPromptOpen(false)
          const resolve = oauthManualResolveRef.current
          oauthManualResolveRef.current = null
          resolve?.(null)
        }}
      />
    </div>
  )
}

function stripMaskedSecrets(creds: Record<string, any>): Record<string, any> {
  const out: Record<string, any> = {}
  for (const [k, v] of Object.entries(creds)) {
    if (v === SECRET_MASK) continue
    out[k] = v
  }
  return out
}
