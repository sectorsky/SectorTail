'use client'
/**
 * バックアップ保存先 (BackupStorageTarget[]) を編集する UI。
 *
 * 機能:
 *  - 保存先の追加・削除
 *  - 保存先種別 (Local / Google Drive / S3 / OneDrive / Dropbox / FTP / FTPS / SFTP / SMB・CIFS) ごとのフォーム表示
 *  - 有効 / 無効 トグル
 *  - 優先順位の指定 (数値入力 + 上下ボタン)
 *  - ファイルマネージャー風 UI による保存先ディレクトリ選択
 *  - 接続確認 (未保存状態でも動作する)
 *  - OAuth 「再ログイン」「再接続」のハンドリング (クライアント情報はフォームで入力)
 *  - 認証状態バッジ / 接続結果バッジ
 *
 * 優先順位は `priority` 昇順でソートされ、バックアップ実行時にも昇順で **直列** にコピーされる。
 *
 * OAuth フロー:
 *   - `window.open()` で認可ウィンドウを開き、ユーザーが Google / OneDrive / Dropbox で許可する。
 *   - 認可サーバーは `redirect_uri=<origin>/oauth/callback?code=...&state=...` に戻る。
 *   - `/oauth/callback` ページ (新規追加) は `window.opener.postMessage(...)` で
 *     親ウィンドウ (この編集 UI) に code と state を通知してくる。
 *   - ここでは `message` を `Promise` で待ち受け、受け取り次第バックエンドの
 *     `/api/backup/destinations/oauth/callback` に code を送ってトークン交換する。
 *   - postMessage が届かない古い環境向けに、`window.prompt` での手動貼り付けを
 *     フォールバックとして残してある。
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
} from '@/components/backup/destination/DestinationForms'
import DestinationBrowserModal from '@/components/backup/destination/DestinationBrowserModal'

interface Props {
  value: BackupStorageTarget[]
  onChange: (targets: BackupStorageTarget[]) => void
}

/** 生の credentials_json 文字列 <-> オブジェクトの往復を隠蔽。 */
function parseCredentials(target: BackupStorageTarget): Record<string, any> {
  if (target.credentials && typeof target.credentials === 'object') return target.credentials
  if (!target.credentials_json) return {}
  try {
    return JSON.parse(target.credentials_json)
  } catch {
    return {}
  }
}

function emptyTarget(index: number): BackupStorageTarget {
  return {
    id: uuidv4(),
    name: `target-${index + 1}`,
    storage_type: 'local',
    remote_path: '',
    root_path_or_id: '',
    priority: index + 1,
    is_enabled: true,
    credentials: { auto_create: true },
    credentials_json: JSON.stringify({ auto_create: true }),
    auth_state: 'configured',
    last_test_status: 'unknown',
  }
}

/**
 * ポップアップからの `postMessage` を待ち受け、`code` / `state` を取得する。
 *
 * - 期限 (ms): `timeoutMs`
 * - 期待される state (認可開始時に受け取ったもの) と突き合わせる
 * - 同一 origin のメッセージだけ受け付ける
 * - ポップアップが閉じられた場合は早期にリジェクト
 *
 * 解決しない (postMessage が届かない) 場合は reject される。
 */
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
      window.clearInterval(popupTimer)
      window.clearTimeout(timeoutTimer)
    }
    const onMessage = (event: MessageEvent) => {
      // 必ず同一 origin のみ許可する
      if (event.origin !== window.location.origin) return
      const data = event.data
      if (!data || typeof data !== 'object') return
      if (data.source !== 'sector-tail-oauth') return
      if (data.type === 'error') {
        settled = true
        cleanup()
        reject(new Error(data.error_description || data.error || 'OAuth failed'))
        return
      }
      if (typeof data.code !== 'string' || !data.code) return
      if (expectedState && data.state && data.state !== expectedState) return
      settled = true
      cleanup()
      resolve({ code: data.code, state: data.state || expectedState })
    }
    const popupTimer = window.setInterval(() => {
      if (popup && popup.closed && !settled) {
        settled = true
        cleanup()
        reject(new Error('popup closed'))
      }
    }, 700)
    const timeoutTimer = window.setTimeout(() => {
      if (!settled) {
        settled = true
        cleanup()
        reject(new Error('timeout'))
      }
    }, timeoutMs)
    window.addEventListener('message', onMessage)
  })
}

export default function BackupStorageTargetsEditor({ value, onChange }: Props) {
  const { t } = useI18n()
  const [browserFor, setBrowserFor] = useState<BackupStorageTarget | null>(null)
  const [testingId, setTestingId] = useState<string | null>(null)
  const [oauthingId, setOauthingId] = useState<string | null>(null)

  // 優先順位昇順でソートして表示 (編集保存時も維持される)
  const sorted = useMemo(
    () =>
      [...value]
        .map((target) => ({
          ...target,
          credentials: parseCredentials(target),
        }))
        .sort((a, b) => a.priority - b.priority || a.name.localeCompare(b.name)),
    [value],
  )

  const commit = (next: BackupStorageTarget[]) => {
    // credentials -> credentials_json を書き戻し、priority を再正規化
    const normalized = next
      .slice()
      .sort((a, b) => a.priority - b.priority || a.name.localeCompare(b.name))
      .map((target, index) => ({
        ...target,
        priority: index + 1,
        credentials_json: JSON.stringify(target.credentials || {}),
      }))
    onChange(normalized)
  }

  const updateOne = useCallback((id: string, patch: Partial<BackupStorageTarget>) => {
    const next = value.map((target) => (target.id === id ? { ...target, ...patch } : target))
    commit(next)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value])

  const patchCredentials = useCallback((id: string, patch: Record<string, any>) => {
    const next = value.map((target) => {
      if (target.id !== id) return target
      const creds = { ...parseCredentials(target), ...patch }
      return { ...target, credentials: creds, credentials_json: JSON.stringify(creds) }
    })
    commit(next)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value])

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
      const res = await backupDestApi.testConnection({
        type: target.storage_type,
        credentials: parseCredentials(target),
        remote_path: target.remote_path || target.root_path_or_id || '',
      })
      const payload = res.data as { success: boolean; message: string; auth_state?: BackupDestinationAuthState }
      updateOne(target.id, {
        auth_state: payload.auth_state || (payload.success ? 'authenticated' : 'error'),
        last_test_status: payload.success ? 'success' : 'failure',
        last_test_message: payload.message,
        last_test_at: new Date().toISOString(),
      })
      if (payload.success) toast.success(`接続 OK (${payload.message})`)
      else toast.error(`接続失敗: ${payload.message}`)
    } catch (exc: any) {
      const msg = exc?.response?.data?.detail || exc?.message || '接続確認に失敗しました'
      updateOne(target.id, {
        auth_state: 'error',
        last_test_status: 'failure',
        last_test_message: msg,
      })
      toast.error(msg)
    } finally {
      setTestingId(null)
    }
  }

  /**
   * OAuth 認可を開始する (Google Drive / OneDrive / Dropbox 向け)。
   *
   * - client_id / redirect_uri が未入力の場合はユーザーに注意する。
   * - 認可 URL が返れば別ウィンドウで開き、
   *   `/oauth/callback` に戻ってきたページからの postMessage を待つ。
   * - postMessage が届かない環境では window.prompt に手動で貼り付けてもらう (後方互換)。
   * - 取得した code は backend の `/api/backup/destinations/oauth/callback` に送ってトークンに交換する。
   */
  const startOAuth = async (target: BackupStorageTarget) => {
    const creds = parseCredentials(target)
    if (!creds.client_id) {
      toast.error('Client ID を先に入力してください')
      return
    }
    // ※ redirect_uri は GCP 側で登録した URI と完全一致させる必要がある。
    //   既定値は `<origin>/oauth/callback` (例: http://localhost:3002/oauth/callback)。
    //   このパスには Next.js 側でページを用意してあるため 404 にはならない。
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
        toast.error('ポップアップがブロックされました。許可してから再試行してください。')
        return
      }

      // まず postMessage を待つ。届けば code と state が自動で取得できる。
      let code = ''
      let receivedState = state
      try {
        const result = await waitForOAuthMessage(state, popup)
        code = result.code
        receivedState = result.state
      } catch (err: any) {
        // postMessage が来なかった/ブロックされた場合は手動貼り付けにフォールバック
        const reason = err?.message || ''
        if (reason === 'popup closed') {
          // 明示的にユーザーが閉じた場合は prompt でリトライ可能に
        }
        const manual = window.prompt(
          'ポップアップからコードを自動取得できませんでした。\n' +
            '認可後の URL に表示された code= の値を貼り付けてください:',
        ) || ''
        if (!manual) {
          toast('認可コード未入力のためキャンセルしました')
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
      patchCredentials(target.id, {
        access_token: payload.access_token,
        refresh_token: payload.refresh_token,
        expires_at: payload.expires_at,
      })
      updateOne(target.id, { auth_state: 'authenticated' })
      toast.success('OAuth 認証に成功しました')
    } catch (exc: any) {
      const msg = exc?.response?.data?.detail || exc?.message || 'OAuth に失敗しました'
      updateOne(target.id, { auth_state: 'error', last_test_message: msg })
      toast.error(msg)
    } finally {
      setOauthingId(null)
      // 成功時にポップアップ側が自動で閉じる想定だが、残っていた場合は明示的に閉じる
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
      toast.error('refresh_token と client_id が必要です')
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
      patchCredentials(target.id, {
        access_token: payload.access_token,
        refresh_token: payload.refresh_token || creds.refresh_token,
        expires_at: payload.expires_at,
      })
      updateOne(target.id, { auth_state: 'authenticated' })
      toast.success('トークンを更新しました')
    } catch (exc: any) {
      toast.error(exc?.response?.data?.detail || exc?.message || 'トークン更新に失敗しました')
    } finally {
      setOauthingId(null)
    }
  }

  const isOAuthType = (type: BackupStorageType) =>
    type === 'google_drive' || type === 'onedrive' || type === 'dropbox'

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

      {sorted.map((target, index) => (
        <div
          key={target.id}
          className="space-y-3 rounded-[28px] border border-pastel-pink/30 bg-gradient-to-br from-white to-pastel-pink/10 p-4 dark:border-dream-border dark:from-dream-surface dark:to-dream-bg"
        >
          {/* Header row */}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2 text-sm font-black text-gray-700 dark:text-white">
              <Cloud size={16} className="text-pink-400" />
              <span>{target.name || t('backup.storage_target')}</span>
              <span className="rounded-full bg-pastel-blue/30 px-2 py-0.5 text-[10px] font-black text-gray-500 dark:bg-dream-bg dark:text-gray-200">
                {STORAGE_TYPE_LABELS[target.storage_type] || target.storage_type}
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
                title="優先度を上げる"
              >
                <ArrowUp size={16} />
              </button>
              <button
                type="button"
                onClick={() => move(target.id, 1)}
                disabled={index === sorted.length - 1}
                className="rounded-2xl p-2 text-gray-500 transition hover:bg-pastel-blue/20 disabled:opacity-30 dark:hover:bg-dream-bg"
                title="優先度を下げる"
              >
                <ArrowDown size={16} />
              </button>
              <button
                type="button"
                onClick={() => remove(target.id)}
                className="rounded-2xl p-2 text-red-400 transition hover:bg-red-50 dark:hover:bg-red-500/10"
                title="削除"
              >
                <Trash2 size={16} />
              </button>
            </div>
          </div>

          {/* Basic meta */}
          <div className="grid gap-3 md:grid-cols-3">
            <label className="block md:col-span-1">
              <span className="mb-1 block text-xs font-bold text-gray-500">表示名</span>
              <input
                value={target.name}
                onChange={(ev) => updateOne(target.id, { name: ev.target.value })}
                className={INPUT}
                placeholder={t('backup.storage_name_placeholder')}
              />
            </label>
            <label className="block md:col-span-1">
              <span className="mb-1 block text-xs font-bold text-gray-500">種別</span>
              <select
                value={target.storage_type}
                onChange={(ev) =>
                  updateOne(target.id, {
                    storage_type: ev.target.value as BackupStorageType,
                    // 種別変更時、credentials は温存するが auth_state をリセット
                    auth_state: 'configured',
                    last_test_status: 'unknown',
                    last_test_message: '',
                  })
                }
                className={INPUT}
              >
                {ALL_STORAGE_TYPES.map((item) => (
                  <option key={item} value={item}>
                    {STORAGE_TYPE_LABELS[item] || item}
                  </option>
                ))}
              </select>
            </label>
            <label className="block md:col-span-1">
              <span className="mb-1 block text-xs font-bold text-gray-500">優先順位 (小さいほど先に実行)</span>
              <input
                type="number"
                min={1}
                value={target.priority}
                onChange={(ev) => updateOne(target.id, { priority: Number(ev.target.value) })}
                className={INPUT}
              />
            </label>
          </div>

          <label className="flex items-center gap-2 text-sm font-bold text-gray-600 dark:text-gray-300">
            <input
              type="checkbox"
              checked={target.is_enabled}
              onChange={(ev) => updateOne(target.id, { is_enabled: ev.target.checked })}
              className="h-4 w-4 accent-pink-500"
            />
            {t('backup.storage_enabled')}
          </label>

          {/* Type-specific form */}
          <DestinationForm
            type={target.storage_type}
            credentials={target.credentials || {}}
            onCredentialsChange={(patch) => patchCredentials(target.id, patch)}
            remotePath={target.remote_path || target.root_path_or_id || ''}
            onRemotePathChange={(p) => updateOne(target.id, { remote_path: p, root_path_or_id: p })}
            onRootBrowseRequest={() => setBrowserFor(target)}
          />

          {/* Action row */}
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <button
              type="button"
              onClick={() => testConnection(target)}
              disabled={testingId === target.id}
              className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-black text-gray-700 transition hover:bg-pastel-blue/20 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
            >
              <Wifi size={14} />
              {testingId === target.id ? '確認中...' : '接続確認'}
            </button>

            <button
              type="button"
              onClick={() => setBrowserFor(target)}
              className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-black text-gray-700 transition hover:bg-pastel-blue/20 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
            >
              <FolderOpen size={14} />
              フォルダ選択
            </button>

            {isOAuthType(target.storage_type) && (
              <>
                <button
                  type="button"
                  onClick={() => startOAuth(target)}
                  disabled={oauthingId === target.id}
                  className="inline-flex items-center gap-1 rounded-2xl bg-gradient-to-r from-pastel-blue to-pastel-pink px-4 py-2 text-xs font-black text-gray-700 shadow-btn disabled:opacity-40"
                >
                  <KeyRound size={14} />
                  {target.auth_state === 'authenticated' ? '再ログイン' : 'OAuth ログイン'}
                </button>
                {parseCredentials(target).refresh_token && (
                  <button
                    type="button"
                    onClick={() => refreshOAuth(target)}
                    disabled={oauthingId === target.id}
                    className="inline-flex items-center gap-1 rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-xs font-black text-gray-700 disabled:opacity-40 dark:border-dream-border dark:bg-dream-bg dark:text-gray-100"
                  >
                    <RefreshCw size={14} />
                    トークン更新
                  </button>
                )}
              </>
            )}

            {target.last_test_message && (
              <span className="ml-auto max-w-xs truncate text-[11px] text-gray-400">
                {target.last_test_message}
              </span>
            )}
          </div>
        </div>
      ))}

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
          title={`${STORAGE_TYPE_LABELS[browserFor.storage_type] || browserFor.storage_type} の保存先フォルダを選択`}
          onConfirm={(path) => {
            updateOne(browserFor.id, { remote_path: path, root_path_or_id: path })
            toast.success('保存先フォルダを更新しました')
          }}
        />
      )}
    </div>
  )
}
