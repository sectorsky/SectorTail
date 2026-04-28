'use client'
/**
 * バックアップ保存先 (BackupStorageTarget[]) を編集する UI。
 *
 * 修正 (今回):
 *   - 不具合 ① :
 *       `deriveAuthState` に target metadata (`has_refresh_token` 等) を渡し、
 *       refresh_token が保存済みなら期限切れでも `authenticated` 表示にする。
 *   - 不具合 ② :
 *       フォルダピッカーから返る `displayPath` を `root_display_path` に保存。
 *       (旧実装: 1 引数しか受け取っていなかった。)
 *   - 不具合 ① :
 *       保存済み destination では DestinationBrowserModal に
 *       `serverId / profileId / targetId` を渡し、
 *       backend の `browseSaved` 端点で DB の真の credentials を使うようにする。
 *       これにより `Authorization: Bearer ••••••••` で起きる ASCII codec エラーを防ぐ。
 *   - 不具合 ⑥ :
 *       OAuth ログイン開始前に、現在の編集中フォーム状態を sessionStorage に
 *       退避する。ポップアップが利用できず親ウィンドウが OAuth プロバイダへ
 *       遷移してしまった場合でも、戻ってきた `/oauth/callback` 経由で
 *       入力途中だったプロファイルを復元できるようにする。
 *       (実復元は BackupProfileModal 側で行う)。
 */
import { useCallback, useMemo, useState } from 'react'
import {
  ArrowDown,
  ArrowUp,
  Cloud,
  FolderOpen,
  KeyRound,
  Plus,
  RefreshCw,
  Trash2,
  Wifi,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { v4 as uuidv4 } from 'uuid'

import {
  BackupDestinationAuthState,
  BackupStorageTarget,
  BackupStorageType,
} from '@/types'
import { backupDestApi } from '@/lib/api'
import { useI18n } from '@/contexts/I18nContext'
import AuthStateBadge, {
  ConnectionResultBadge,
} from '@/components/backup/destination/AuthStateBadge'
import {
  ALL_STORAGE_TYPES,
  DestinationForm,
  INPUT,
  STORAGE_TYPE_LABELS,
  useStorageTypeLabel,
} from '@/components/backup/destination/DestinationForms'
import DestinationBrowserModal from '@/components/backup/destination/DestinationBrowserModal'
import {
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
  /** 修正 (不具合 ① / ⑦): 保存済みプロファイルでは serverId / profileId が渡される。 */
  serverId?: string
  profileId?: string | null
  /**
   * 修正 (不具合 ⑦): OAuth ログイン直前にフォーム状態を保存するためのコールバック。
   *   親 (BackupProfileModal) が sessionStorage に書き出す責務を持つ。
   */
  onPersistDraftBeforeOAuth?: () => void
  /**
   * 修正 (不具合 ①):
   *   OAuth ログイン完了直後に呼ばれる。
   *   親側で backdrop クリックガードをセットしたり、復元可能な draft を
   *   再退避したりするために使う。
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

// 修正 (不具合 ①):
//   localStorage ブリッジの共通キー。 oauth/callback ページと同一の値。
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
      if (expectedState && data.state && data.state !== expectedState) return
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
    // 修正 (不具合 ①):
    //   postMessage が何らかの理由で届かなかった場合のフォールバック。
    //   oauth/callback ページが localStorage へ書いた結果を定期ポーリング + storage イベントで拾う。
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
        if (expectedState && data.state && data.state !== expectedState) return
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
        // 修正 (不具合 ①):
        //   popup が閉じたときも、先に localStorage bridge を一度試してから
        //   reject する。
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
          )
          return {
            ...target,
            credentials,
            auth_state: derived,
          }
        })
        .sort((a, b) => a.priority - b.priority || a.name.localeCompare(b.name)),
    [value],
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
    commit(list)
  }

  const testConnection = async (target: BackupStorageTarget) => {
    setTestingId(target.id)
    try {
      const sendCreds = stripMaskedSecrets(parseCredentials(target))
      const res = await backupDestApi.testConnection({
        type: target.storage_type,
        credentials: sendCreds,
        remote_path: target.remote_path || target.root_path_or_id || '',
      })
      const payload = res.data as {
        success: boolean
        message: string
        auth_state?: BackupDestinationAuthState
      }
      applyTargetPatch(target.id, {
        auth_state: payload.auth_state || (payload.success ? 'authenticated' : 'error'),
        last_test_status: payload.success ? 'success' : 'failure',
        last_test_message: payload.message,
        last_test_at: new Date().toISOString(),
      })
      if (payload.success) {
        toast.success(t('backup.destination.connectOk', { message: payload.message }))
      } else {
        toast.error(t('backup.destination.connectFail', { message: payload.message }))
      }
    } catch (exc: any) {
      const msg = exc?.response?.data?.detail || exc?.message || t('backup.destination.testFailed')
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

  const startOAuth = async (target: BackupStorageTarget) => {
    const creds = parseCredentials(target)
    if (!creds.client_id) {
      toast.error(t('backup.destination.oauthClientIdRequired'))
      return
    }
    if (creds.client_secret === SECRET_MASK) {
      // 修正 (不具合 ①): client_secret がマスク状態 (= 保存済み) なのに
      //   平文を送れない ad-hoc OAuth 開始は実行できない。
      //   既存 client_secret を再入力するようガイド。
      toast.error(t('backup.destination.oauthClientSecretReentry'))
      return
    }

    // 修正 (不具合 ⑥): OAuth に飛ぶ前に、編集途中フォームを sessionStorage へ退避。
    //   ポップアップが阻止された場合や同一ウィンドウ遷移になった場合の保険。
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
        client_id: creds.client_id,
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
      } catch (err: any) {
        const manual =
          window.prompt(t('backup.destination.oauthManualPrompt')) || ''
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
        client_id: creds.client_id,
        client_secret: creds.client_secret || '',
        redirect_uri,
      })
      const payload = token.data as {
        access_token: string
        refresh_token?: string
        expires_at?: number
      }

      const credsPatch: Record<string, any> = {
        access_token: payload.access_token,
        expires_at: payload.expires_at,
      }
      if (payload.refresh_token) {
        credsPatch.refresh_token = payload.refresh_token
      }
      applyTargetPatch(
        target.id,
        {
          auth_state: 'authenticated',
          last_test_status: 'success',
          last_test_message: 'OAuth authenticated',
          last_test_at: new Date().toISOString(),
          // OAuth 直後はフロント上で has_* も真に揃える (refresh_token 未取得は据え置き)。
          has_access_token: true,
          has_client_secret: true,
          has_refresh_token: !!payload.refresh_token || target.has_refresh_token,
        },
        credsPatch,
      )
      // 修正 (不具合 ①):
      //   OAuth ログイン完了を親モーダルに通知する。
      //   親は backdrop close を一時的にガードし、さらに draft を再退避する。
      try {
        onOAuthCompleted?.()
      } catch {
        /* noop */
      }
      toast.success(t('backup.destination.oauthSuccess'))
    } catch (exc: any) {
      const msg = exc?.response?.data?.detail || exc?.message || t('backup.destination.oauthFailed')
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
    if (!creds.refresh_token || !creds.client_id) {
      toast.error(t('backup.destination.oauthRefreshMissing'))
      return
    }
    if (creds.refresh_token === SECRET_MASK || creds.client_secret === SECRET_MASK) {
      toast.error(t('backup.destination.oauthRefreshMissing'))
      return
    }
    setOauthingId(target.id)
    try {
      const res = await backupDestApi.oauthRefresh({
        type: target.storage_type,
        refresh_token: creds.refresh_token,
        client_id: creds.client_id,
        client_secret: creds.client_secret || '',
      })
      const payload = res.data as { access_token: string; refresh_token?: string; expires_at?: number }
      const refreshPatch: Record<string, any> = {
        access_token: payload.access_token,
        expires_at: payload.expires_at,
      }
      if (payload.refresh_token) {
        refreshPatch.refresh_token = payload.refresh_token
      }
      applyTargetPatch(
        target.id,
        { auth_state: 'authenticated', last_test_message: 'token refreshed' },
        refreshPatch,
      )
      toast.success(t('backup.destination.tokenRefreshed'))
    } catch (exc: any) {
      toast.error(exc?.response?.data?.detail || exc?.message || t('backup.destination.tokenRefreshFailed'))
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
        // 修正 (不具合 ①): refresh ボタンの可視判定はマスクされた refresh_token も考慮しない
        //   (refresh は実値要求なので)。ただし「保存済み」表示自体は metadata で出す。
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
                  message={target.last_test_message}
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
                applyTargetPatch(target.id, { remote_path: p, root_path_or_id: p })
              }
              onRootBrowseRequest={() => openFolderPicker(target)}
              authState={target.auth_state as BackupDestinationAuthState}
              authHint={hint}
              busy={testingId === target.id || oauthingId === target.id}
            />

            {/* 修正 (不具合 ①): 保存済みクレデンシャルの metadata バナー。 */}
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

                {target.last_test_message && (
                  <span className="ml-auto max-w-xs truncate text-[11px] text-gray-400">
                    {target.last_test_message}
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
          // 修正 (不具合 ① / ②): 保存済みプロファイル所属ターゲットなら DB credentials 経由で
          //   ブラウズする (browseSaved)。これにより `Authorization: Bearer ••••••••` 由来の
          //   ASCII codec エラーを回避し、表示パスもサーバー側で組み立てられる。
          serverId={serverId}
          profileId={profileId || undefined}
          targetId={browserFor.id}
          target={browserFor}
          onConfirm={(path, displayPath) => {
            // 修正 (不具合 ②): displayPath を root_display_path として保存。
            applyTargetPatch(browserFor.id, {
              remote_path: path,
              root_path_or_id: path,
              root_display_path: displayPath || '',
            })
            toast.success(t('backup.destination.rootUpdated'))
          }}
        />
      )}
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
