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
 *   - `/oauth/callback` ページは `window.opener.postMessage(...)` で
 *     親ウィンドウ (この編集 UI) に code と state を通知してくる。
 *   - ここでは `message` を `Promise` で待ち受け、受け取り次第バックエンドの
 *     `/api/backup/destinations/oauth/callback` に code を送ってトークン交換する。
 *   - postMessage が届かない古い環境向けに、`window.prompt` での手動貼り付けを
 *     フォールバックとして残してある。
 *
 * ──────────────────────────────────────────────────────────────────────
 * 修正の主旨 (本リビジョン):
 *   1. OAuth 成功時に、`patchCredentials` と `updateOne` を **別々に** 呼んでいたため、
 *      useCallback にキャプチャされた `value` が stale になり、
 *      credentials の更新が auth_state の更新で巻き戻されていた。
 *      → `applyTargetPatch(id, patch, credsPatch)` を 1 回で完結させる実装に変更。
 *   2. `auth_state` を、ユーザー入力変化に合わせて毎レンダリングで再導出する
 *      (`deriveAuthState` を利用)。これにより:
 *        - Client ID / Client Secret が未入力なら `not_configured`
 *        - 入力済みでも OAuth 前なら `configured`
 *        - access_token があれば `authenticated`
 *        - expires_at を過ぎていれば `expired`
 *      が自動で反映される。
 *   3. OAuth 型でアクセストークンが無いまま「フォルダ選択」を押した場合は、
 *      モーダルを開かず toast でガイドする (以前は空モーダル + 謎の
 *      `'access_token'` エラー表示だった)。
 *   4. **ボタン重複表示の解消**:
 *      各保存先フォームの下部 (旧 DestinationAuthFooter) にも OAuth/接続確認
 *      ボタンがあり、かつここ (下段アクション行) にも同じボタン群があったため、
 *      1 保存先につきボタンが 2 個ずつ表示されていた。
 *      → フォーム側は badge + hint だけに縮退し、
 *         **ここの action row を唯一の操作ポイント** とする。
 *      加えて action row は保存先種別に応じて出し分ける:
 *        - OAuth 系 (google_drive/onedrive/dropbox):
 *            [OAuth ログイン / 再ログイン] + [トークン更新(ある場合のみ)] + [フォルダ選択]
 *        - S3 / FTP / FTPS / SFTP / SMB: [接続確認] + [フォルダ選択]
 *        - Local: 何も出さない (フォームの値で完結)
 *   5. すべての文言は i18n キー (`t(...)`) を介して描画する。
 *   6. バックエンドがマスクして返した `••••••••` は「登録済みシークレット」を示すため、
 *      deriveAuthState / canBrowseDestination ともにマスクを「値あり」として扱う
 *      (`isSecretPresent`)。再編集時に強制再入力を求めない。
 * ──────────────────────────────────────────────────────────────────────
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
}

/** 生の credentials_json 文字列 <-> オブジェクトの往復を隠蔽。 */
function parseCredentials(target: BackupStorageTarget): Record<string, any> {
  return readCredentials(target)
}

function emptyTarget(index: number): BackupStorageTarget {
  // 修正: ローカルディスクは「基本タブ」で扱うため、
  //       高度設定の初期 external destination は Google Drive を採用する。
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
    // 初期状態は "not_configured" にして、入力が揃い次第 derive で昇格させる
    auth_state: 'not_configured',
    last_test_status: 'unknown',
  }
}

/**
 * ポップアップからの `postMessage` を待ち受け、`code` / `state` を取得する。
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
  const storageTypeLabel = useStorageTypeLabel()
  const [browserFor, setBrowserFor] = useState<BackupStorageTarget | null>(null)
  const [testingId, setTestingId] = useState<string | null>(null)
  const [oauthingId, setOauthingId] = useState<string | null>(null)

  // 優先順位昇順でソートし、さらに auth_state をフィールド状態から **毎レンダリングで派生**。
  // ユーザーの入力変化にそのまま UI が追随するようになる。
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

  /**
   * 1 ターゲットに対する「target フィールドのパッチ」と
   * 「credentials 内のパッチ」を **1 回の commit** にまとめる。
   *
   * 旧実装では patchCredentials と updateOne を連続で呼んでいたが、
   * useCallback に束ねた `value` クロージャが古く、
   * OAuth 後に credentials が auth_state 更新で巻き戻される致命的バグがあった。
   * (ユーザー報告: フォルダ選択で「'access_token'」だけが表示される)
   */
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
      // 修正: サーバーに送る credentials ではマスク値は送信しない
      //       (バックエンドは既に DB に保存済みの値で復号テストを行う)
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

  /**
   * OAuth 認可を開始する (Google Drive / OneDrive / Dropbox 向け)。
   *
   * 旧実装では
   *   patchCredentials(id, { access_token, ... })
   *   updateOne(id, { auth_state: 'authenticated' })
   * を別々に呼んでおり、後者の stale closure で前者の credentials が
   * 巻き戻される不具合があった。
   * 本修正で applyTargetPatch で一括更新する形に書き換え、
   * access_token が確実に state に残るようにしている。
   */
  const startOAuth = async (target: BackupStorageTarget) => {
    const creds = parseCredentials(target)
    if (!creds.client_id) {
      toast.error(t('backup.destination.oauthClientIdRequired'))
      return
    }
    // 修正: マスク済み client_secret はそのままサーバーに送らない
    //       (client_secret=`••••••••` だと Google が reject するため、
    //        クライアント側の state が mask しかない場合は改めて入力を促す)
    if (creds.client_secret === SECRET_MASK) {
      toast.error(t('backup.destination.oauthClientIdRequired'))
      return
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

      // credentials (access_token / refresh_token / expires_at) と
      // auth_state (='authenticated') を "同じ commit" で反映。
      // 修正 (今回): Google は二回目以降の認可で refresh_token を返さないことがある。
      // 　　payload.refresh_token が未取得なら、既存の refresh_token を保持し
      // 　　クライアント状態も上書きしないようにする。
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
        },
        credsPatch,
      )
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
      // 修正: マスク値ではサーバー側でも復号できないため、ここから呼ばない。
      //       バックエンドでは DB から復号して refresh するエンドポイントが必要。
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
      // 修正 (今回): refresh レスポンスで refresh_token が返らないことを考慮し、
      //       返ってきたときだけ credentials 上書きする。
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

  /** フォルダ選択を開く前の事前チェック */
  const openFolderPicker = (target: BackupStorageTarget) => {
    const creds = parseCredentials(target)
    if (!canBrowseDestination(target.storage_type, creds)) {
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
        const cannotBrowse = !canBrowseDestination(target.storage_type, creds)
        const oauth = isOAuthType(target.storage_type)
        const hasRefreshToken = isSecretPresent(creds.refresh_token) && creds.refresh_token !== SECRET_MASK
        // 修正: Local はアクション行を描画しない (フォームの値だけで完結)。
        const showActionRow = target.storage_type !== 'local'
        return (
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

            {/* Basic meta */}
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
                      // 種別変更時は auth_state / test 履歴をリセット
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

            {/* Type-specific form (下部には認証状態ラベルのみ) */}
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

            {/*
              修正: **唯一の** アクション行。
              保存先種別に応じて OAuth ログイン / 接続確認 / フォルダ選択 を出し分ける。
              旧来は各フォーム下にも同じボタンが並んでおり、種別ごとに 2 つずつ
              ボタンが出ていたが、フォーム側をバッジ+ヒントだけにした上で
              action row をここに一本化した。
            */}
            {showActionRow && (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                {oauth ? (
                  // --- OAuth 系: [OAuth ログイン] + [トークン更新] + [フォルダ選択] ---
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
                  // --- 非 OAuth 系 (S3/FTP/FTPS/SFTP/SMB): [接続確認] + [フォルダ選択] ---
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
          onConfirm={(path, displayPath) => {
            // 修正: Google Drive など ID ベース保存先は「人間が読めるパス」も一緒に保存し、
            //       プロファイル表示やピッカー再読込時に folder ID 生文字列が見えないようにする。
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

/**
 * 修正: バックエンドに送る credentials のうち、`••••••••` マスク値は送信前に除外する。
 *       マスクは「DB の値を維持」の意思表示なので、サーバー側のテスト用 adhoc endpoint
 *       にそのまま送ってしまうと Access Key やトークンとして利用できない。
 */
function stripMaskedSecrets(creds: Record<string, any>): Record<string, any> {
  const out: Record<string, any> = {}
  for (const [k, v] of Object.entries(creds)) {
    if (v === SECRET_MASK) continue
    out[k] = v
  }
  return out
}
