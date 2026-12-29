// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Axios-based API client with interceptors, error handling, auth headers, and endpoint modules.
 * JA: インターセプター、エラーハンドリング、認証ヘッダー、およびエンドポイント群を提供するAxiosクライアント。
 */

import axios from 'axios'
import Cookies from 'js-cookie'
// / フック外 (axios インターセプタ / 通知ポーラー) から
// 内蔵フォールバック辞書を直接引くための参照 (i18n 必須要件)。
import toast from 'react-hot-toast'
import { BUILTIN_FALLBACK_JA, BUILTIN_FALLBACK_EN, type LangData } from '@/contexts/i18nFallbacks'
//  高危険操作の再認証ヘルパー (lib/reauth.ts)。
// ・withReauth: 再認証要求 (403 + i18n:auth.reauth_required) 時にモーダル → 自動再試行
// ・getReauthToken: 再試行リクエストへの X-Reauth-Token ヘッダ自動付与
import { logger } from '@/lib/logger'
import { getReauthToken, withReauth } from '@/lib/reauth'
import type {
  Automation,
  AutomationDefinition,
  AutomationDefinitions,
  AutomationPayload,
  AutomationPreview,
} from '@/lib/automation/types'
import type { AutomationTaskItem } from '@/lib/automation/taskTypes'
import type { UiPreferences } from '@/contexts/AuthContext'
import type {
  DashboardLayoutItem,
  DashboardLayoutResponse,
  DashboardOverview,
  DashboardPresetId,
  ServerClonePayload,
  CrashAnalysis,
  ServerCrashOverview,
  ServerLaunchResponse,
  WorldResetOverview,
  WorldResetTargets,
  ServerLogContentResponse,
  ServerLogFileListResponse,
  SystemHealthResponse,
  SystemUpdateCheckResponse,
  SystemUpdateJobStatus,
  SystemUpdateStartResponse,
  SystemUpdateZipInspectResponse,
} from '@/types'

declare module 'axios' {
  export interface AxiosRequestConfig {
    /**
 * EN: If true, bypass logger.error emission in common response interceptor.
 * JA: trueの場合、共通レスポンスインターセプターでのlogger.error出力をバイパスする。
 */
    skipErrorLog?: boolean
    /**
 * EN: Bypass error logging for specified HTTP status codes (e.g. [404]).
 * JA: 指定したHTTPステータスコード（例: [404]）のエラーログ出力をバイパスする。
 */
    suppressErrorStatuses?: number[]
    /**
 * EN: Indicates whether request was initiated while document was hidden in background.
 * JA: ドキュメントが非表示（バックグラウンド）中に開始されたリクエストかを示すフラグ。
 */
    _startedWhileHidden?: boolean
  }
}

/**
 * API ベース URL の解決ロジック (同一オリジンプロキシ / HTTPS / リバースプロキシ対応)
 *
 * 解決優先度:
 *   1. `NEXT_PUBLIC_API_URL` が明示指定されていれば必ずそれを使う (CI / Docker compose 等)。
 *   2. SSR 中 (window 未定義) は localhost:11443 にフォールバック。
 *   3. ブラウザ環境下 (typeof window !== 'undefined')
 *      → HTTP / HTTPS を問わず常に同一オリジン (window.location.origin) を使用する。
 *        Next.js の rewrites (next.config.js) により、/api/* はバックエンド (11443) へ
 *        サーバー間プロキシされるため、ローカル IP (192.168.x.x) や他端末からのアクセス時でも
 *        ブラウザ側の CORS エラー (Failed to fetch) を原理的に 100% 防止できる。
 */
/**
 * EN: Resolve backend port for SSR fallbacks matching next.config.js precedence (APP_PORT > 11443; never read FRONTEND PORT).
 * JA: SSR 時フォールバック用に next.config.js と同一優先順 (APP_PORT > 11443; run-next.js が設定する PORT は非参照) で解決する。
 */
function resolveSsrBackendPort(): string {
  const rawPort = (process.env.APP_PORT || '11443').trim()
  const parsedPort = Number(rawPort)
  return Number.isInteger(parsedPort) && parsedPort >= 1 && parsedPort <= 65535
    ? String(parsedPort)
    : '11443'
}

export function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  if (typeof window === 'undefined') return `http://localhost:${resolveSsrBackendPort()}`
  return window.location.origin
}

export function getWsBase(): string {
  if (typeof window === 'undefined') return `ws://localhost:${resolveSsrBackendPort()}`
  //  直接ポート接続が必要な環境向けの明示上書きのみ残す。
  if (process.env.NEXT_PUBLIC_WS_URL) return process.env.NEXT_PUBLIC_WS_URL
  if (process.env.NEXT_PUBLIC_API_URL) {
    return process.env.NEXT_PUBLIC_API_URL.replace(/^http/, 'ws')
  }
  //  HTTP API (getApiBase) と方針統一: 常に同一オリジン (window.location.host)
  // の WS を既定とし、Next.js rewrites 経由でバックエンドへ到達させる。
  // これにより HTTPS / リバースプロキシ / LAN IP 直打ちの全経路で
  // WS が HTTP API と同一の到達性を持つ。
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}`
}

/**
 * EN: Resolve localized API error messages outside React hooks context.
 * JA: Reactフック外コンテキストからローカライズされたAPIエラーメッセージを解決する。
 */
export function resolveBuiltinMessage(key: string): string {
  let code = 'en_US'
  try {
    code = localStorage.getItem('sector-tail-lang')
      || ((typeof navigator !== 'undefined' && (navigator.language || '').startsWith('ja')) ? 'ja_JP' : 'en_US')
  } catch { /* noop */ }
  const pick = (d: LangData): string | undefined => {
    let cur: any = d
    for (const part of key.split('.')) {
      if (cur == null || typeof cur !== 'object') return undefined
      cur = cur[part]
    }
    return typeof cur === 'string' ? cur : undefined
  }
  const primary: LangData = code.startsWith('ja') ? BUILTIN_FALLBACK_JA : BUILTIN_FALLBACK_EN
  const secondary: LangData = code.startsWith('ja') ? BUILTIN_FALLBACK_EN : BUILTIN_FALLBACK_JA
  return pick(primary) ?? pick(secondary) ?? key
}

export const BACKGROUND_GRACE_MS = 3000
let lastVisibilityTransitionAt = typeof document !== 'undefined' ? Date.now() : 0

if (typeof document !== 'undefined') {
  document.addEventListener('visibilitychange', () => {
    lastVisibilityTransitionAt = Date.now()
  })
}

/**
 * EN: Safely check whether document is hidden in background (SSR-safe).
 * JA: ドキュメントが非表示（バックグラウンド移行中）であるかを安全に判定する（SSRセーフ）。
 */
export function isDocumentHidden(): boolean {
  if (typeof document === 'undefined') return false
  return document.visibilityState === 'hidden' || document.hidden
}

/**
 * EN: Check whether error is benign network termination caused by mobile app backgrounding.
 * JA: モバイルやブラウザのバックグラウンド移行による通信切断エラーであるかを判定する。
 */
export function isBackgroundNetworkError(err: unknown): boolean {
  if (!axios.isAxiosError(err)) return false
  // サーバーからの明示レスポンス (4xx/5xx) はネットワーク遮断エラーではない
  if (err.response) return false

  const isNetErr =
    err.code === 'ERR_NETWORK' ||
    err.message === 'Network Error' ||
    err.code === 'ECONNABORTED' ||
    err.code === 'ETIMEDOUT'

  if (!isNetErr) return false

  const now = Date.now()
  const isHidden = isDocumentHidden()
  const inGracePeriod = now - lastVisibilityTransitionAt < BACKGROUND_GRACE_MS
  const startedWhileHidden = Boolean((err.config as any)?._startedWhileHidden)

  return isHidden || inGracePeriod || startedWhileHidden
}

const API_BASE = getApiBase()

export const CSRF_COOKIE_NAME = 'st_csrf_token'
export const CSRF_HEADER_NAME = 'X-CSRF-Token'
const UNSAFE_HTTP_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

/**
 * EN: Read non-HttpOnly double-submit CSRF cookie issued by the backend upon authentication.
 * JA: 認証時にバックエンドから発行された Double-Submit 用 CSRF Cookie 値を取得する。
 */
export function getCsrfToken(): string {
  if (typeof document === 'undefined') return ''
  return Cookies.get(CSRF_COOKIE_NAME) || ''
}

/**
 * EN: Build request headers attaching X-CSRF-Token automatically for state-changing HTTP methods.
 * JA: 状態変更 HTTP メソッドに対して X-CSRF-Token ヘッダーを自動付与したヘッダー辞書を構築する。
 */
export function buildCsrfHeaders(
  method: string,
  extra?: Record<string, string>,
): Record<string, string> {
  const headers: Record<string, string> = { ...(extra || {}) }
  if (UNSAFE_HTTP_METHODS.has(method.toUpperCase())) {
    const csrf = getCsrfToken()
    if (csrf) headers[CSRF_HEADER_NAME] = csrf
  }
  return headers
}

/**
 * EN: Limits for requests that rightly take longer than the usual 30 seconds. A server gets up to a minute to stop before it
 *     is deleted, and folders can hold hundreds of thousands of files. next.config.js allows the proxy the same time.
 * JA: 通常の 30 秒より長くかかって当然のリクエストの制限時間。サーバーは削除の前に停止まで最大 1 分待ち、フォルダには
 *     数十万のファイルが入ることがある。next.config.js では、中継にも同じ時間を認めている。
 */
const SERVER_DELETE_TIMEOUT_MS = 180_000
const FILE_WORK_TIMEOUT_MS = 600_000
/** EN: Other places can be slow to answer. JA: 別の場所にある保存先は、応答に時間がかかることがある。 */
const DESTINATION_TIMEOUT_MS = 180_000

const api = axios.create({
  baseURL: `${API_BASE}/api`,
  timeout: 30000,
  withCredentials: true,
})

api.interceptors.request.use((config) => {
  ;(config as any)._startedWhileHidden = isDocumentHidden()
  // EN: Strip trailing slash cleanly to preserve relative API routing parity.
  // JA: 相対 API パスのトレーリングスラッシュを除去して 307 リダイレクトを防止する。
  if (config.url && config.url.length > 1 && config.url.endsWith('/') && !config.url.includes('?')) {
    config.url = config.url.replace(/\/+$/, '')
  }
  // EN: Convert internal X-Skip-Error-Log header into request config before network transmission.
  // JA: 内部制御ヘッダー X-Skip-Error-Log をフラグへ変換しネットワーク送信前に除去する。
  const skipHeader = config.headers?.['X-Skip-Error-Log'] ?? config.headers?.['x-skip-error-log']
  if (skipHeader !== undefined) {
    if (String(skipHeader).toLowerCase() !== 'false' && String(skipHeader) !== '0') {
      config.skipErrorLog = true
    }
    delete config.headers['X-Skip-Error-Log']
    delete config.headers['x-skip-error-log']
  }
  const method = String(config.method || 'GET').toUpperCase()
  if (UNSAFE_HTTP_METHODS.has(method)) {
    const csrfToken = getCsrfToken()
    if (csrfToken && config.headers) {
      if (typeof (config.headers as { set?: (key: string, value: string) => void }).set === 'function') {
        ;(config.headers as { set: (key: string, value: string) => void }).set(CSRF_HEADER_NAME, csrfToken)
      } else {
        config.headers[CSRF_HEADER_NAME] = csrfToken
      }
    }
  }
  // EN: Attach one-time step-up reauthentication token consumed cleanly per retry attempt.
  // JA: 再認証完了直後の再試行リクエストに再認証トークンを 1 回だけ付与する。
  const reauthToken = getReauthToken()
  if (reauthToken) config.headers['X-Reauth-Token'] = reauthToken
  return config
})

const SERVER_ICON_PATH_RE = /\/servers\/[^/?#]+\/icon(?:[/?#]|$)/

/**
 * EN: Suppress network disconnect error logs and 401 redirects during system restart polling.
 * JA: システム再起動待機中は通信切断エラーログおよび401強制遷移を抑止する。
 */
let isSystemRestarting = false
export function setSystemRestarting(active: boolean): void {
  isSystemRestarting = active
}

/**
 * EN: Return whether an intentional update or rollback restart cycle is in progress.
 * JA: 更新またはロールバックに伴う計画的再起動待機中であるかを返却します。
 */
export function getIsSystemRestarting(): boolean {
  return isSystemRestarting
}

api.interceptors.response.use(
  (res) => res,
  (err) => {
    //  401 ハンドリングの修正:
    //   ・旧コードの `!window.location.pathname.includes('/')` は全パスが '/'
    //     を含むため常に false で、ログイン画面へ一切遷移しないバグだった。
    //   ・修正後は「ログイン画面以外」かつ「認証系エンドポイント以外」かつ
    //     「認証付きリクエストだった場合」に限り Cookie を削除してログイン
    //     画面へ遷移する (未ログイン状態の 401 で無意味な遷移を起こさない)。
    //   ・トーストは i18n キー auth.session_expired を内蔵辞書で解決して表示。
    const status = err.response?.status
    const url: string = err.config?.url || ''
    const hadAuth = Boolean(err.config?.headers?.Authorization || getCsrfToken())
    const isAuthPath = url.includes('/auth/')
    const detail = err.response?.data?.detail
    const isCanceled =
      axios.isCancel(err) || err?.code === 'ERR_CANCELED' || err?.name === 'AbortError'
    const isClientLogEndpoint = url.includes('/system/client-logs')
    const isReauthChallenge = status === 403 && detail === 'i18n:auth.reauth_required'
    const isUnauthBootstrap = status === 401 && !hadAuth
    const skipByFlag = Boolean(err.config?.skipErrorLog)
    const suppressStatuses: number[] = Array.isArray(err.config?.suppressErrorStatuses)
      ? err.config.suppressErrorStatuses
      : []
    const skipByStatus = typeof status === 'number' && suppressStatuses.includes(status)
    const isExpectedServerIcon404 = status === 404 && SERVER_ICON_PATH_RE.test(url)
    const shouldSkipGlobalErrorLog =
      skipByFlag || skipByStatus || isExpectedServerIcon404 || isSystemRestarting
    const isBackgroundNetErr = isBackgroundNetworkError(err)

    if (
      !isCanceled &&
      !isClientLogEndpoint &&
      !isReauthChallenge &&
      !isUnauthBootstrap &&
      !shouldSkipGlobalErrorLog &&
      !isBackgroundNetErr
    ) {
      err.__sectorTailLogged = true
      const method = String(err.config?.method || 'GET').toUpperCase()
      const detailSuffix = typeof detail === 'string' ? ` [${detail}]` : ''
      const summary = `API error: ${method} ${url || '(unknown)'} -> ${status ?? err?.code ?? 'NETWORK_ERROR'}${detailSuffix}`
      if (err instanceof Error) {
        logger.error(summary, err)
      } else {
        logger.error(summary)
      }
    } else if (isBackgroundNetErr) {
      // モバイルバックグラウンド移行／画面復帰直後のネットワーク遮断は
      // Next.js の Console Error オーバーレイを誘発しないよう warn レベルで静かに記録する
      err.__sectorTailLogged = true
      const method = String(err.config?.method || 'GET').toUpperCase()
      logger.warn(
        `Suppressed background network error during page hidden/resume: ${method} ${url || '(unknown)'} -> ${err?.code ?? 'NETWORK_ERROR'}`,
      )
    } else if (shouldSkipGlobalErrorLog) {
      err.__sectorTailLogged = true
    }

    if (
      status === 401 && !isSystemRestarting && hadAuth && !isAuthPath &&
      typeof window !== 'undefined' && window.location.pathname !== '/'
    ) {
      clearAuthCookie()
      toast.error(resolveBuiltinMessage('auth.session_expired'))
      window.location.replace('/')
    }
    if (
      status === 403 &&
      detail === 'i18n:auth.password_change_required' &&
      typeof window !== 'undefined' &&
      window.location.pathname !== '/security' &&
      window.location.pathname !== '/'
    ) {
      window.location.replace('/security')
    }

    // EN: Notify the global StartupHealthGate whenever backend/gateway errors (502/503/504/proxy 500) occur.
    // JA: 502/503/504 やプロキシ接続拒否 (非JSON 500)・通信遮断を検知した際に待機ゲート画面へ通知する。
    const isProxyConnRefused = status === 500 && typeof err.response?.data !== 'object'
    const isGatewayOrNetDown =
      status === 502 ||
      status === 503 ||
      status === 504 ||
      isProxyConnRefused ||
      (!err.response &&
        (err?.code === 'ERR_NETWORK' ||
          err?.message === 'Network Error' ||
          err?.code === 'ECONNABORTED' ||
          err?.code === 'ETIMEDOUT'))
    if (
      typeof window !== 'undefined' &&
      !isCanceled &&
      !isSystemRestarting &&
      !isBackgroundNetErr &&
      !isClientLogEndpoint &&
      !url.includes('/system/health') &&
      isGatewayOrNetDown
    ) {
      const codeLabel = status ? `HTTP ${status}` : String(err?.code || 'ERR_NETWORK')
      window.dispatchEvent(
        new CustomEvent('sectortail:server-unreachable', { detail: { code: codeLabel } }),
      )
    }
    return Promise.reject(err)
  },
)

export const authApi = {
  login: (username: string, password: string) => {
    const form = new URLSearchParams()
    form.append('username', username)
    form.append('password', password)
    return api.post('/auth/login', form, { headers: { 'Content-Type': 'application/x-www-form-urlencoded' } })
  },
  me: () => api.get('/auth/me', { suppressErrorStatuses: [401], skipErrorLog: true }),
  logout: () => api.post('/auth/logout'),
  // EN: Complete step-2 MFA sign-in using mfa_token plus TOTP or recovery code.
  // JA: 中間 mfa_token と TOTP またはリカバリーコードでログイン第 2 段階を完了する。
  mfaVerify: (token: string, code: string) => api.post('/auth/mfa/verify', { token, code }),
  //  初回 MFA セットアップ (ログイン途中のシークレット発行 / 全ユーザー対象)。
  mfaBootstrap: (token: string) => api.post('/auth/mfa/bootstrap', { token }),
  //  運用区分「任意」のユーザーが初回セットアップをスキップしてログイン完了する。
  mfaSkip: (token: string) => api.post('/auth/mfa/skip', { token }),
  //  ログイン時の MFA 設定案内を「次回から表示しない」にする
  // (ログイン画面のチェックボックスから呼び出す。セキュリティ設定で再表示可能)。
  mfaDismiss: (token: string) => api.post('/auth/mfa/dismiss', { token }),
}

export function clearAuthCookie() {
  Cookies.remove('token', { path: '/' })
  Cookies.remove(CSRF_COOKIE_NAME, { path: '/' })
}

export const serverApi = {
  list: () => api.get('/servers'),
  reorder: (serverIds: string[]) => api.put('/servers/reorder', { server_ids: serverIds }),
  get: (id: string) => api.get(`/servers/${id}`),
  create: (data: any) => api.post('/servers', data),
  clone: (id: string | number, payload: ServerClonePayload) => cloneServer(id, payload),
  update: (id: string, data: any) => api.patch(`/servers/${id}`, data),
  //  サーバー削除は高危険操作のため再認証 (withReauth) を必須化。
  delete: (id: string, deleteFiles = false) => withReauth(() => api.delete(`/servers/${id}`, { params: { delete_files: deleteFiles }, timeout: SERVER_DELETE_TIMEOUT_MS })),
  start: (id: string) => api.post<ServerLaunchResponse>(`/servers/${id}/start`),
  stop: (id: string) => api.post(`/servers/${id}/stop`),
  restart: (id: string) => api.post<ServerLaunchResponse>(`/servers/${id}/restart`),
  //  強制停止は高危険操作のため再認証 (withReauth) を必須化。
  forceKill: (id: string) => withReauth(() => api.post(`/servers/${id}/force-kill`)),
  getCrashes: (id: string) => api.get<ServerCrashOverview>(`/servers/${id}/crashes`),
  resetCrashGuard: (id: string) => api.post(`/servers/${id}/crash-guard/reset`),
  analyzeLog: (id: string, logId: string) =>
    api.get<CrashAnalysis>(`/servers/${id}/logs/analysis`, { params: { log_id: logId } }),
  acceptEula: (id: string) => api.post(`/servers/${id}/eula`),
  downloadJar: (id: string) => api.post(`/servers/${id}/download-jar`),
  cancelDownload: (id: string, notificationId?: string) =>
    api.post<{
      message: string
      server_id: string
      cancelled_active_job: boolean
      reconciled_notifications: number
    }>(`/servers/${id}/download/cancel`, notificationId ? { notification_id: notificationId } : {}),
  status: (id: string) => api.get(`/servers/${id}/status`),
  getStatus: (id: string) => api.get(`/servers/${id}/status`),
  getMcVersions: (includeSnapshots = false) =>
    api.get('/servers/mc-versions', { params: { include_snapshots: includeSnapshots } }),
  getServerTypes: () => api.get('/servers/server-types'),
  getFabricVersions: (mcVersion: string) =>
    api.get(`/servers/fabric-versions?mc_version=${encodeURIComponent(mcVersion)}`),
  getFabricLoaders: (mcVersion: string) =>
    api.get('/servers/fabric-loaders', { params: { mc_version: mcVersion } }),
  getFabricInstallers: () => api.get('/servers/fabric-installers'),
  getForgeVersions: (mcVersion: string) =>
    api.get('/servers/forge-versions', { params: { mc_version: mcVersion } }),
  getNeoForgeVersions: () => api.get('/servers/neoforge-versions'),
  getPaperVersions: () => api.get('/servers/paper-versions'),
  getPaperBuilds: (mcVersion: string) =>
    api.get('/servers/paper-builds', { params: { mc_version: mcVersion } }),
  getPurpurVersions: () => api.get('/servers/purpur-versions'),
  getPurpurBuilds: (mcVersion: string) =>
    api.get('/servers/purpur-builds', { params: { mc_version: mcVersion } }),
  getFoliaVersions: () => api.get('/servers/folia-versions'),
  getFoliaBuilds: (mcVersion: string) =>
    api.get('/servers/folia-builds', { params: { mc_version: mcVersion } }),
  getVelocityVersions: () => api.get('/servers/velocity-versions'),
  getVelocityBuilds: (version: string) =>
    api.get('/servers/velocity-builds', { params: { version } }),
  getBungeeCordVersions: () => api.get('/servers/bungeecord-versions'),
  getYouerVersions: () => api.get('/servers/youer-versions'),
  getGeyserVersions: () => api.get('/servers/geyser-versions'),
  getGeyserBuilds: (version: string) =>
    api.get('/servers/geyser-builds', { params: { version } }),
  getBedrockConnectVersions: () => api.get('/servers/bedrock-connect-versions'),
  getMcXboxBroadcastVersions: () => api.get('/servers/mc-xbox-broadcast-versions'),
  getWaterdogpeVersions: () => api.get('/servers/waterdogpe-versions'),
  getViaproxyVersions: () => api.get('/servers/viaproxy-versions'),
  getBedrockVersion: (channel: 'stable' | 'preview' = 'stable') =>
    api.get('/servers/bedrock-version', { params: { channel } }),
  getDownloadPreview: (
    params: Record<string, string | number | undefined>,
    signal?: AbortSignal,
  ) =>
    api.get('/servers/download-preview', {
      params,
      signal,
      skipErrorLog: true,
    } as any),
  systemInfo: () => api.get('/servers/system/info'),
  broadcast: (id: string, message: string) => api.post(`/servers/${id}/broadcast`, { message }),
  launchPreview: (id: string, data: any) => api.post(`/servers/${id}/launch-preview`, data),
  //  RCON パスワード再生成 (高危険操作のため再認証 withReauth を必須化)。
  regenerateRcon: (id: string) => withReauth(() => api.post(`/servers/${id}/rcon/regenerate`)),
  // EN: Unified server import session endpoints (/api/v1/import/*).
  // JA: 共通インポートセッション基盤 (/api/v1/import/*) クライアント API。
  importCreateSession: (data: any) => api.post('/v1/import/sessions', data),
  importPatchSession: (id: string, data: any) => api.patch(`/v1/import/sessions/${id}`, data),
  importGetSession: (id: string) => api.get(`/v1/import/sessions/${id}`),
  importListSessions: (params: any = {}) => api.get('/v1/import/sessions', { params }),
  // EN: Register one page of the file list, or one archive; registering it again resumes an earlier upload.
  // JA: ファイル一覧の 1 ページ、または 1 つの圧縮ファイルを登録する。もう一度登録すると、以前のアップロードを再開できる。
  importRegisterFiles: (id: string, data: { scan: string; files: [string, number, number][]; empty_dirs: string[]; final: boolean }) =>
    api.post(`/v1/import/sessions/${id}/files`, data, { timeout: 120000 }),
  importSkipFiles: (id: string, fileIds: number[]) =>
    api.post(`/v1/import/sessions/${id}/skip`, { file_ids: fileIds }, { timeout: 120000 }),
  importCommit: (id: string, data: { eula_accepted: boolean }) =>
    api.post(`/v1/import/sessions/${id}/commit`, data),
  importCancel: (id: string) => api.delete(`/v1/import/sessions/${id}`),
  importLocalCreate: (data: any) => api.post('/v1/import/local', data),
  importListLocalDirectories: () => api.get('/v1/import/local/directories'),
  getProperties: (id: string | number) => api.get(`/servers/${id}/properties`),
  updateProperties: (id: string | number, updates: Record<string, any>, deletedKeys?: string[]) =>
    api.put(
      `/servers/${id}/properties`,
      deletedKeys && deletedKeys.length > 0 ? { updates, deleted_keys: deletedKeys } : { updates },
    ),
  getWorldInfo: (id: string | number) => api.get(`/servers/${id}/world`),
  resetDimension: (id: string | number, dimensionId: string) =>
    api.post(`/servers/${id}/world/reset-dimension`, { dimension_id: dimensionId }, { timeout: 0 }),
  listWorldResetTargets: (id: string | number) => api.get<WorldResetTargets>(`/servers/${id}/world/reset-targets`),
  getWorldResetOverview: (id: string | number) => api.get<WorldResetOverview>(`/servers/${id}/world/reset-jobs`),
  cancelWorldResetReservation: (id: string | number) => api.delete(`/servers/${id}/world/reset-jobs/active`),
  importWorld: (id: string | number, file: Blob | File) => {
    const f = new FormData()
    f.append('file', file)
    return api.post(`/servers/${id}/world/import`, f, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  exportWorld: (id: string | number) =>
    api.get(`/servers/${id}/world/export`, { responseType: 'blob' }),
  listWorldResetBackups: (id: string | number) =>
    api.get(`/servers/${id}/world/reset-backups`),
  restoreWorldResetBackup: (id: string | number, filename: string) =>
    api.post(`/servers/${id}/world/reset-backups/restore`, { filename }, { timeout: 0 }),
  upgradeVersion: (
    id: string | number,
    data: {
      target_version: string
      target_type?: string
      target_server_type?: string
      target_build?: string
      loader_version?: string
      installer_version?: string
      forge_version?: string
      neoforge_version?: string
      bedrock_manual_url?: string
      bedrock_channel?: 'stable' | 'preview'
    },
  ) => api.post(`/servers/${id}/upgrade`, data, { timeout: 600000 }),
  updateResourceLimits: (id: string | number, data: { memory_max_mb?: number | null; cpu_quota_percent?: number | null }) =>
    api.put(`/servers/${id}/resource-limits`, data),
}

export const serverTagApi = {
  listForServer: (serverId: string) => api.get(`/servers/${serverId}/tags`),
  create: (serverId: string, name: string) =>
    api.post(`/servers/${serverId}/tags`, { name }),
  update: (serverId: string, tagId: string, name: string) =>
    api.patch(`/servers/${serverId}/tags/${tagId}`, { name }),
  remove: (serverId: string, tagId: string) =>
    api.delete(`/servers/${serverId}/tags/${tagId}`),
  listAll: () => api.get('/servers/tags'),
}

export const consoleApi = {
  sendCommand: (id: string, command: string) => api.post(`/console/${id}/command`, { command }),
  getLogs: (id: string, lines = 200) => api.get(`/console/${id}/logs`, { params: { lines } }),
  clearLogs: (id: string) => api.delete(`/console/${id}/logs`),
  issueWsTicket: (id: string) =>
    api.post<{ ticket: string; expires_in: number; expires_at: string }>(`/console/${id}/ws-ticket`),
}

/**
 * EN: Fetch categorized list of server logs, rotated archives (.log.gz), and crash reports.
 * JA: サーバーの最新稼働ログ、過去ログアーカイブ（.log.gz）、およびクラッシュレポートの一覧を取得する。
 */
export function getServerLogFiles(serverId: string | number) {
  return api.get<ServerLogFileListResponse>(`/servers/${serverId}/logs/files`)
}

/**
 * EN: Fetch decompressed and structured log content for a specific server log or crash report.
 * JA: 指定されたサーバーログまたはクラッシュレポートの展開済み本文・構造化行データを取得する。
 */
export function getServerLogContent(serverId: string | number, logId: string, tailLines?: number) {
  return api.get<ServerLogContentResponse>(`/servers/${serverId}/logs/content`, {
    params: { log_id: logId, ...(tailLines != null ? { tail_lines: tailLines } : {}) },
  })
}

/**
 * EN: Download a server log or crash report file as a Blob stream with optional .gz decompression and IP masking.
 * JA: 指定されたサーバーログまたはクラッシュレポートをBlobとしてダウンロードする（.gz 展開および IP マスクに対応）。
 */
export function downloadServerLogFile(serverId: string | number, logId: string, decompress = true, maskIp = false) {
  return api.get<Blob>(`/servers/${serverId}/logs/download`, {
    params: { log_id: logId, decompress, mask_ip: maskIp },
    responseType: 'blob',
  })
}

export const fileApi = {
  list: (serverId: string, path = '') => api.get(`/files/${serverId}/list`, { params: { path } }),
  search: (serverId: string, q: string, path = '', maxResults = 200) =>
    api.get(`/files/${serverId}/search`, { params: { q, path, max_results: maxResults } }),
  read: (serverId: string, path: string, encoding?: string) =>
    api.get(`/files/${serverId}/read`, { params: encoding ? { path, encoding } : { path } }),
  // EN: Write file contents; defaults to utf-8 on backend when encoding is omitted.
  // JA: ファイル内容を書き込む（encoding 省略時は UTF-8 として保存）。
  write: (serverId: string, path: string, content: string, encoding?: string) =>
    api.post(`/files/${serverId}/write`, encoding ? { path, content, encoding } : { path, content }),
  delete: (serverId: string, path: string) => api.delete(`/files/${serverId}/delete`, { params: { path }, timeout: FILE_WORK_TIMEOUT_MS }),
  move: (serverId: string, src: string, dst: string) => api.post(`/files/${serverId}/move`, { src, dst }, { timeout: FILE_WORK_TIMEOUT_MS }),
  copy: (serverId: string, src: string, dst: string) => api.post(`/files/${serverId}/copy`, { src, dst }, { timeout: FILE_WORK_TIMEOUT_MS }),
  mkdir: (serverId: string, path: string) => api.post(`/files/${serverId}/mkdir`, { path }),
  chmod: (serverId: string, path: string, mode: string) => api.post(`/files/${serverId}/chmod`, { path, mode }),
  // EN: Resumable uploads. The contents are sent by lib/upload, which reports progress and retries.
  // JA: 再開できるアップロード。中身の送信は、進み具合の表示と再試行を行う lib/upload が担当する。
  createUpload: (serverId: string, data: { path: string; total_files: number; total_bytes: number }) =>
    api.post(`/files/${serverId}/uploads`, data),
  listUploads: (serverId: string) => api.get(`/files/${serverId}/uploads`),
  getUpload: (serverId: string, id: string) => api.get(`/files/${serverId}/uploads/${id}`),
  registerUpload: (serverId: string, id: string, page: { scan: string; files: [string, number, number][]; empty_dirs: string[]; final: boolean }) =>
    api.post(`/files/${serverId}/uploads/${id}/files`, page, { timeout: 120000 }),
  answerUpload: (serverId: string, id: string, policy: 'overwrite' | 'skip' | 'keep_both') =>
    api.post(`/files/${serverId}/uploads/${id}/conflicts`, { policy }, { timeout: 120000 }),
  skipUpload: (serverId: string, id: string, fileIds: number[]) =>
    api.post(`/files/${serverId}/uploads/${id}/skip`, { file_ids: fileIds }, { timeout: 120000 }),
  placeUpload: (serverId: string, id: string, mode?: 'stop' | 'now') =>
    api.post(`/files/${serverId}/uploads/${id}/place`, { mode }),
  cancelUpload: (serverId: string, id: string) => api.delete(`/files/${serverId}/uploads/${id}`),
  // EN: Issue short-lived one-time download tickets so raw JWTs never appear in download URLs.
  // JA: 生の JWT を URL クエリへ露出させないための短命ワンタイムダウンロードチケットを発行する。
  requestDownloadTicket: async (serverId: string, path: string) => {
    const res = await api.post(`/files/${serverId}/download-ticket`, { path })
    return res.data as { ticket: string; expires_at: string }
  },
  buildTicketedUrl: (serverId: string, ticket: string) =>
    `${getApiBase()}/api/files/${serverId}/download?ticket=${encodeURIComponent(ticket)}`,
  rename: (serverId: string, oldPath: string, newName: string) => api.post(`/files/${serverId}/rename`, { old_path: oldPath, new_name: newName }),
  compress: (serverId: string, paths: string[], destName: string, format: 'zip' | 'tar.gz' = 'zip') =>
    api.post(`/files/${serverId}/compress`, { paths, dest_name: destName, format }, { timeout: FILE_WORK_TIMEOUT_MS }),
  extract: (serverId: string, path: string, destDir?: string) =>
    api.post(`/files/${serverId}/extract`, destDir ? { path, dest_dir: destDir } : { path }, { timeout: FILE_WORK_TIMEOUT_MS }),
  batchDelete: (serverId: string, paths: string[]) => api.post(`/files/${serverId}/batch-delete`, { paths }, { timeout: FILE_WORK_TIMEOUT_MS }),
  batchMove: (serverId: string, paths: string[], dstDir: string) => api.post(`/files/${serverId}/batch-move`, { paths, dst_dir: dstDir }, { timeout: FILE_WORK_TIMEOUT_MS }),
  batchCopy: (serverId: string, paths: string[], dstDir: string) => api.post(`/files/${serverId}/batch-copy`, { paths, dst_dir: dstDir }, { timeout: FILE_WORK_TIMEOUT_MS }),
  batchDownload: (serverId: string, paths: string[]) => api.post(`/files/${serverId}/batch-download`, { paths }, { responseType: 'blob' }),
}

export const backupApi = {
  listOAuthClients: (serverId: string) => api.get(`/backup/${serverId}/oauth-clients`),
  recommendedTargets: (serverId: string) => api.get(`/backup/${serverId}/recommended-targets`),
  listProfiles: (serverId: string) => api.get(`/backup/${serverId}/profiles`),
  createProfile: (serverId: string, data: any) =>
    withReauth(() => api.post(`/backup/${serverId}/profiles`, data)),
  updateProfile: (serverId: string, profileId: string, data: any) =>
    withReauth(() => api.patch(`/backup/${serverId}/profiles/${profileId}`, data)),
  deleteProfile: (serverId: string, profileId: string, purgeConnections = false) =>
    api.delete(`/backup/${serverId}/profiles/${profileId}`, { params: { purge_connections: purgeConnections } }),
  connections: (serverId: string) => api.get(`/backup/${serverId}/connections`),
  deleteConnection: (serverId: string, connectionId: string) => api.delete(`/backup/${serverId}/connections/${connectionId}`),
  runProfile: (serverId: string, profileId: string) => api.post(`/backup/${serverId}/profiles/${profileId}/run`),
  cancelJob: (serverId: string, notifId: string) => api.post(`/backup/${serverId}/jobs/${notifId}/cancel`),
  list: (serverId: string) => api.get(`/backup/${serverId}/list`),
  checkSource: (serverId: string, body: BackupSourceBody) => api.post(`/backup/${serverId}/check-source`, body),
  preview: (serverId: string, body: BackupSourceBody & { password?: string }) =>
    api.post(`/backup/${serverId}/preview`, body, { timeout: DESTINATION_TIMEOUT_MS }),
  restorePlan: (serverId: string, body: BackupSourceBody) => api.post(`/backup/${serverId}/restore-plan`, body),
  restore: (serverId: string, body: BackupSourceBody & { options: unknown }) => api.post(`/backup/${serverId}/restore`, body),
  clearInterruptedRestore: (serverId: string) => api.delete(`/backup/${serverId}/restore-state`),
  serverStatus: (serverId: string) => api.get(`/backup/${serverId}/server-status`),
  fetch: (serverId: string, body: BackupSourceBody) => api.post(`/backup/${serverId}/fetch`, body),
  fetchState: (serverId: string, body: BackupSourceBody) => api.post(`/backup/${serverId}/fetch-state`, body),
  resendHeld: (serverId: string, backupId: string) => api.post(`/backup/${serverId}/held/${backupId}/resend`),
  discardHeld: (serverId: string, backupId: string) => api.delete(`/backup/${serverId}/held/${backupId}`),
  delete: (serverId: string, body: { backup_id?: string; path: string; delete_remote: boolean }) =>
    api.delete(`/backup/${serverId}/delete`, { data: body, timeout: DESTINATION_TIMEOUT_MS }),
  // EN: The time an upload takes depends on the archive, so only the connection itself can end it.
  // JA: 送信にかかる時間はアーカイブ次第のため、時間では打ち切らない。
  upload: (serverId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return api.post(`/backup/${serverId}/upload`, form, { timeout: 0 })
  },
  /**
   * EN: Returns an address the browser can download by itself, so large archives never pass through the page's memory.
   * JA: ブラウザが自力でダウンロードできるアドレスを返す。大きなアーカイブを画面のメモリに載せずに済む。
   */
  downloadUrl: async (serverId: string, body: BackupSourceBody & { decrypt: boolean; password?: string }): Promise<string> => {
    const { data } = await api.post(`/backup/${serverId}/download-ticket`, body)
    return `${API_BASE}/api/backup/${serverId}/download?ticket=${encodeURIComponent(data.ticket)}`
  },
}

/** EN: Which backup a request is about, and from where it is read. JA: 対象のバックアップと、その取り出し元。 */
export interface BackupSourceBody {
  backup_id?: string
  path: string
  profile_id?: string
  source?: unknown
}

export const backupDestApi = {
  types: () => api.get('/backup/destinations/types'),
  testConnection: (payload: any) => api.post('/backup/destinations/test-connection', payload),
  browse: (payload: any) => api.post('/backup/destinations/browse', payload),
  oauthStart: (payload: any) => api.post('/backup/destinations/oauth/start', payload),
  oauthCallback: (payload: any) => api.post('/backup/destinations/oauth/callback', payload),
  oauthRefresh: (payload: any) => api.post('/backup/destinations/oauth/refresh', payload),

  list: (serverId: string, profileId: string) =>
    api.get(`/backup/${serverId}/profiles/${profileId}/destinations`),
  testSaved: (serverId: string, profileId: string, targetId: string) =>
    api.post(`/backup/${serverId}/profiles/${profileId}/destinations/${targetId}/test-connection`),
  browseSaved: (
    serverId: string,
    profileId: string,
    targetId: string,
    payload: {
      path?: string | null
      search?: string | null
      override_target?: {
        storage_type: string
        credentials: Record<string, any>
        credentials_json?: string
        remote_path?: string
        root_path_or_id?: string
        name?: string
      }
    },
  ) => api.post(
    `/backup/${serverId}/profiles/${profileId}/destinations/${targetId}/browse`,
    payload,
  ),
  selectRoot: (serverId: string, profileId: string, targetId: string, body: any) =>
    api.post(`/backup/${serverId}/profiles/${profileId}/destinations/${targetId}/select-root`, body),
  uploadTo: (serverId: string, profileId: string, targetId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return api.post(`/backup/${serverId}/profiles/${profileId}/destinations/${targetId}/upload`, form)
  },
  reorder: (serverId: string, profileId: string, order: string[]) =>
    api.post(`/backup/${serverId}/profiles/${profileId}/destinations/reorder`, { order }),
}

export const playerApi = {
  online: (serverId: string, refresh = false) =>
    api.get(`/players/${serverId}/online`, refresh ? { params: { refresh: true } } : undefined),
  whitelist: (serverId: string) => api.get(`/players/${serverId}/whitelist`),
  whitelistAdd: (serverId: string, player: string) => api.post(`/players/${serverId}/whitelist/add`, { player }),
  whitelistRemove: (serverId: string, player: string) => api.post(`/players/${serverId}/whitelist/remove`, { player }),
  getWhitelistConfig: (serverId: string) => api.get<{ supported: boolean; enabled: boolean; property_key: string | null }>(`/players/${serverId}/whitelist/config`),
  setWhitelistConfig: (serverId: string, enabled: boolean) => api.patch<{ supported: boolean; enabled: boolean; property_key: string; applied: string }>(`/players/${serverId}/whitelist/config`, { enabled }),
  banned: (serverId: string) => api.get(`/players/${serverId}/banned`),
  ban: (serverId: string, player: string, reason = '') => api.post(`/players/${serverId}/ban`, { player, reason }),
  unban: (serverId: string, player: string) => api.post(`/players/${serverId}/unban`, { player }),
  ops: (serverId: string) =>
    api.get<{ ops: { name?: string; uuid?: string; xuid?: string; level?: number; permission?: string; bypassesPlayerLimit?: boolean }[] }>(
      `/players/${serverId}/ops`,
    ),
  op: (serverId: string, player: string, level?: number, bypassesPlayerLimit?: boolean) =>
    api.post<{ message: string; applied: string; level?: number; requires_reload?: boolean }>(`/players/${serverId}/op`, {
      player,
      ...(level !== undefined ? { level } : {}),
      ...(bypassesPlayerLimit !== undefined ? { bypasses_player_limit: bypassesPlayerLimit } : {}),
    }),
  updateOpLevel: (serverId: string, player: string, level: number, bypassesPlayerLimit?: boolean) =>
    api.patch<{ message: string; level: number; requires_reload: boolean }>(`/players/${serverId}/ops/level`, {
      player,
      level,
      ...(bypassesPlayerLimit !== undefined ? { bypasses_player_limit: bypassesPlayerLimit } : {}),
    }),
  bannedIps: (serverId: string) =>
    api.get<{ banned_ips: { ip: string; created?: string; source?: string; expires?: string; reason?: string }[]; supported: boolean }>(
      `/players/${serverId}/banned-ips`,
    ),
  banIp: (serverId: string, ip: string, reason = '') =>
    api.post<{ message: string; ip: string; applied: string }>(`/players/${serverId}/ban-ip`, { ip, reason }),
  unbanIp: (serverId: string, ip: string) =>
    api.post<{ message: string; ip: string; applied: string }>(`/players/${serverId}/unban-ip`, { ip }),
  deop: (serverId: string, player: string) => api.post(`/players/${serverId}/deop`, { player }),
  kick: (serverId: string, player: string, reason = '') => api.post(`/players/${serverId}/kick`, { player, reason }),
  history: (serverId: string | number, lang?: string) =>
    api.get(`/players/${serverId}/history`, { params: lang ? { lang } : undefined }),
  detail: (
    serverId: string | number,
    playerIdentifier: string,
    lang?: string,
    signal?: AbortSignal,
  ) =>
    api.get(`/players/${serverId}/player/${encodeURIComponent(playerIdentifier)}/detail`, {
      params: lang ? { lang } : undefined,
      signal,
    }),
  itemIconUrl: (serverId: string | number, namespace: string, itemName: string, hash?: string, tint?: string) => {
    const base = `${getApiBase()}/api/servers/${serverId}/players/item-icon/${namespace}/${itemName}`
    const params = new URLSearchParams()
    if (hash) params.set('hash', hash)
    if (tint) params.set('tint', tint)
    const query = params.toString()
    return query ? `${base}?${query}` : base
  },
  itemRenderSpec: (serverId: string | number, namespace: string, itemName: string) =>
    api.get(`/servers/${serverId}/players/item-render-spec/${namespace}/${itemName}`),
  itemIconCacheBatch: (
    serverId: string | number,
    icons: { render_hash: string; png_base64: string }[]
  ) => api.post(`/servers/${serverId}/players/item-icon-cache`, { icons }),
}

/**
 * EN: Return browser-accessible URL for server-icon.png with optional cache busting.
 * JA: 任意のキャッシュバストを付与した server-icon.png のブラウザアクセス用URLを生成する。
 */
export function getServerIconUrl(serverId: number | string, cacheBust?: string | number): string {
  const base = `${getApiBase()}/api/servers/${serverId}/icon`
  return cacheBust !== undefined ? `${base}?t=${cacheBust}` : base
}

/**
 * EN: Upload server icon PNG blob to the server root directory via PUT request.
 * JA: PUTリクエスト経由でサーバーディレクトリ直下へ server-icon.png をアップロードする。
 */
export async function uploadServerIcon(serverId: number | string, file: Blob | File): Promise<any> {
  const form = new FormData()
  form.append('file', file)
  return api.put(`/servers/${serverId}/icon`, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

/**
 * EN: Delete custom server-icon.png file reverting display to default edition icon.
 * JA: カスタム server-icon.png を削除し、エディション別既定アイコン表示へ戻す。
 */
export async function deleteServerIcon(serverId: number | string): Promise<any> {
  return api.delete(`/servers/${serverId}/icon`)
}

/**
 * EN: Clone an existing server instance copying data files and configurations.
 * JA: データファイルと設定を複製して既存サーバーインスタンスのクローンを作成する。
 */
export async function cloneServer(serverId: number | string, payload: ServerClonePayload): Promise<any> {
  return api.post(`/servers/${serverId}/clone`, payload)
}

/**
 * EN: Server icon API client exposing URL resolver, upload, and deletion functions.
 * JA: サーバーアイコンのURL解決、アップロード、削除操作を提供するクライアント。
 */
export const serverIconApi = {
  getUrl: getServerIconUrl,
  upload: uploadServerIcon,
  remove: deleteServerIcon,
}

/**
 * EN: Server metrics API client handling queries, summaries, capabilities, and historical samples.
 * JA: サーバーメトリクス、サマリー、計測能力、および履歴サンプルを取得するAPIクライアント。
 */
export interface MetricsQueryParams {
  hours?: number
  start?: string
  end?: string
  granularity?: 'raw'
  limit?: number
  offset?: number
}
export const metricsApi = {
  get: (serverId: string, params: number | MetricsQueryParams = 24) => {
    const query: Record<string, string | number> =
      typeof params === 'number' ? { hours: params } : {
        ...(params.hours !== undefined ? { hours: params.hours } : {}),
        ...(params.start ? { start: params.start } : {}),
        ...(params.end ? { end: params.end } : {}),
        ...(params.granularity ? { granularity: params.granularity } : {}),
        ...(params.limit !== undefined ? { limit: params.limit } : {}),
        ...(params.offset !== undefined ? { offset: params.offset } : {}),
      }
    return api.get(`/metrics/${serverId}`, { params: query })
  },
  // 期間集計サマリー (KPI カード + 稼働率)
  // hours 数値に加え {start,end} (検証済み UTC ISO) を受理する。
  summary: (serverId: string, params: number | Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/summary`, {
      params: typeof params === 'number' ? { hours: params } : params,
    }),
  // サーバー個別の計測能力情報
  capabilities: (serverId: string) =>
    api.get(`/metrics/${serverId}/capabilities`),
  // プラットフォーム共通の計測能力情報
  platformCapabilities: () => api.get('/metrics/capabilities/platform'),
  // 全サーバー最新状態サマリー
  serverSummary: () => api.get('/metrics/summary'),
  // プレイヤー分析
  playerAnalysis: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/player-analysis`, { params }),
  // EN: Player detail analysis settings and salt rotation management.
  // JA: プレイヤー詳細分析の設定およびソルト更新管理。
  playerAnalysisSettings: (serverId: string) =>
    api.get(`/metrics/${serverId}/player-analysis/settings`),
  updatePlayerAnalysisSettings: (serverId: string, data: { enabled: boolean }) =>
    api.post(`/metrics/${serverId}/player-analysis/settings`, data),
  rotatePlayerSalt: (serverId: string) =>
    api.post(`/metrics/${serverId}/player-analysis/rotate-salt`),
  // EN: Cross-organization summary metrics aggregation.
  // JA: 組織横断メトリクスサマリー集計。
  organizationSummary: () =>
    api.get('/metrics/organization/summary'),
  // 曜日×時間ヒートマップ
  heatmap: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/heatmap`, { params }),
  // 複数サーバー比較
  compare: (params: Record<string, string | number>) =>
    api.get('/metrics/compare', { params }),
  // メトリクス相関イベント (グラフマーカー用)
  getEvents: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/events`, { params }),
  // CSV/JSON エクスポート (Blob ダウンロード)
  exportFile: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/export`, { params, responseType: 'blob', timeout: 120000 }),
  // 生データ取得 (カーソルページング / ソート方向)
  getRaw: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}`, { params }),
  // 粒度集計 (5m / 1h / 1d、min/max/avg/p95)
  aggregate: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/aggregate`, { params }),
  // ベースライン比較 (前日 / 前週 / 前月 / イベント前後)
  baseline: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/baseline`, { params }),
  // 容量予測
  forecast: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/forecast`, { params }),
  // 変更イベント (グラフマーカー) の手動登録
  createEvent: (serverId: string, data: { event_type: string; label?: string; detail?: Record<string, any>; occurred_at?: string }) =>
    api.post(`/metrics/${serverId}/events`, data),
  // 日次 / 週次レポート (自己完結 HTML)
  report: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/report`, { params, responseType: 'text', timeout: 120000 }),
  //  日次 / 週次レポート PDF (ネイティブ PDF バイナリ Blob)
  reportPdf: (serverId: string, params: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/report`, { params: { ...params, format: 'pdf' }, responseType: 'blob', timeout: 120000 }),
  // EN: Organization-wide summary metrics scoped by effective user permissions.
  // JA: 権限スコープが適用された組織横断メトリクスサマリー。
  orgSummary: () => api.get('/metrics/org/summary'),
  // EN: Retention policy and deletion preview for collected time-series metrics.
  // JA: 収集された時系列メトリクスの保持ポリシーおよび削除プレビュー。
  retentionPolicy: () => api.get('/metrics/retention/policy'),
  // EN: Trigger manual metrics retention purge across raw and rollup telemetry tables.
  // JA: 生サンプルおよび集計ロールアップテーブルに対して手動保持データ削除を実行する。
  runRetention: () => api.post('/metrics/retention/run'),
  // EN: Statistical anomaly detection and Bollinger bands for a single server metric.
  // JA: 単一サーバー指標に対する統計的異常検知およびボリンジャーバンドを取得する。
  anomalies: (serverId: string, params?: Record<string, string | number>) =>
    api.get(`/metrics/${serverId}/anomalies`, { params }),
  // EN: Delete a manually registered server change event marker.
  // JA: 手動登録されたサーバー変更イベントマーカーを削除する。
  deleteEvent: (serverId: string, eventId: string) =>
    api.delete(`/metrics/${serverId}/events/${encodeURIComponent(eventId)}`),
  // EN: Machine-readable privacy policy and data governance statement.
  // JA: 個人情報保護方針およびデータガバナンス方針の機械可読記述。
  privacyPolicy: (lang?: string) =>
    api.get('/metrics/privacy/policy', { params: lang ? { lang } : {} }),
}

/**
 * EN: Scheduled metrics report (daily / weekly PDF) API client.
 * JA: 定型レポート（日次 / 週次 PDF）APIクライアント。
 */
export const reportsApi = {
  dailyPdf: (serverId: string, params?: Record<string, string | number>) =>
    api.get('/reports/daily/pdf', {
      params: { server_id: serverId, ...(params || {}) },
      responseType: 'blob',
      timeout: 120000,
    }),
  weeklyPdf: (serverId: string, params?: Record<string, string | number>) =>
    api.get('/reports/weekly/pdf', {
      params: { server_id: serverId, ...(params || {}) },
      responseType: 'blob',
      timeout: 120000,
    }),
}

/**
 * EN: Saved dashboard custom view API client.
 * JA: 保存済みダッシュボードカスタムビューAPIクライアント。
 */
export const viewsApi = {
  list: () => api.get('/metrics/views'),
  create: (data: { name: string; config: Record<string, any>; share_scope?: string; shared_user_ids?: string[] }) =>
    api.post('/metrics/views', data),
  update: (id: string, data: any) => api.patch(`/metrics/views/${id}`, data),
  remove: (id: string) => api.delete(`/metrics/views/${id}`),
}

/**
 * EN: Alert operational rules and incidents API client.
 * JA: アラートルールおよびインシデント管理APIクライアント。
 */
export const alertApi = {
  capabilities: () => api.get('/alerts/capabilities'),
  listRules: (serverId?: string) =>
    api.get('/alerts/rules', { params: serverId ? { server_id: serverId } : {} }),
  createRule: (data: any) => api.post('/alerts/rules', data),
  updateRule: (id: string, data: any) => api.patch(`/alerts/rules/${id}`, data),
  deleteRule: (id: string) => api.delete(`/alerts/rules/${id}`),
  toggleRule: (id: string) => api.post(`/alerts/rules/${id}/toggle`),
  silenceRule: (id: string, payload: { minutes?: number; silenced_until?: string; clear?: boolean }) =>
    api.post(`/alerts/rules/${id}/silence`, payload),
  dryRunRule: (id: string) => api.post(`/alerts/rules/${id}/dry-run`),
  dryRunDraft: (payload: any) => api.post('/alerts/rules/dry-run', payload),
  listIncidents: (params: any = {}) => api.get('/alerts/incidents', { params }),
  getIncident: (id: string) => api.get(`/alerts/incidents/${id}`),
  updateIncident: (id: string, data: any) => api.patch(`/alerts/incidents/${id}`, data),
  executeAction: (id: string, action: string) =>
    withReauth(() => api.post(`/alerts/incidents/${id}/execute`, { action })),
  approveAction: (id: string, payload: { decision: 'approve' | 'reject'; action?: string }) =>
    payload.decision === 'approve'
      ? withReauth(() => api.post(`/alerts/incidents/${id}/approve`, payload))
      : api.post(`/alerts/incidents/${id}/approve`, payload),
  testChannel: (channel: 'email' | 'webhook' | 'discord') =>
    api.post('/alerts/channels/test', { channel }),
}

export const userApi = {
  // [既存] 検索 (q) / フィルタ (role, status) / 並び替え (sort_by, sort_dir) に対応。
  list: (params: any = {}) => api.get('/users', { params }),
  create: (data: any) => api.post('/users', data),
  update: (id: string, data: any) => api.patch(`/users/${id}`, data),
  //  ユーザー削除は高危険操作のため再認証 (withReauth) を必須化。
  delete: (id: string) => withReauth(() => api.delete(`/users/${id}`)),
  updateMyLanguage: (language_preference: string) => api.patch('/users/me/language', { language_preference }),
  updateMyUiPreferences: (data: Partial<UiPreferences>) => api.patch<UiPreferences>('/users/me/ui-preferences', data),
  changeMyPassword: (data: { current_password: string; new_password: string }) =>
    api.post('/users/me/password', data),
  resetPassword: (id: string, new_password: string) =>
    api.post(`/users/${id}/password`, { new_password }),
  //  ユーザーへのロール割り当て取得 / 一括置き換え。
  getRoles: (id: string) => api.get(`/users/${id}/roles`),
  assignRoles: (id: string, role_ids: string[]) =>
    api.put(`/users/${id}/roles`, { role_ids }),
  //  ユーザー単位個別権限 (permission grant)。
  //   upsert: 同一キー・同一スコープは上書き (冪等)。server_id 省略 = 全サーバー。
  listPermissionGrants: (id: string) => api.get(`/users/${id}/permission-grants`),
  upsertPermissionGrant: (id: string, data: {
    permission_key: string
    effect: 'allow' | 'deny'
    server_id?: string | null
    expires_at?: string | null
    reason?: string
  }) => api.post(`/users/${id}/permission-grants`, data),
  deletePermissionGrant: (id: string, grantId: string) =>
    api.delete(`/users/${id}/permission-grants/${grantId}`),
  //  実効権限一覧 (ロール由来 + 個別由来の合成結果と由来情報)。
  effectivePermissions: (id: string) => api.get(`/users/${id}/effective-permissions`),
  myEffectivePermissions: () => api.get('/users/me/effective-permissions'),
  myDataExport: () => api.get('/users/me/data-export'),
  //  MFA 管理 (ユーザー管理画面からのみ)。
  //   運用区分の変更は mfa.policy.change 権限、強制解除は mfa.force_reset 権限が必要。
  //   対象は自分より権限レベルが低いユーザーのみ (バックエンドで強制)。
  getMfa: (id: string) => api.get(`/users/${id}/mfa`),
  setMfaPolicy: (id: string, policy: 'required' | 'optional' | 'disabled') =>
    api.put(`/users/${id}/mfa/policy`, { policy }),
  forceResetMfa: (id: string) => withReauth(() => api.post(`/users/${id}/mfa/force-reset`)),
}

/**
 * EN: Role management and permission matrix API client.
 * JA: ロール管理およびパーミッション定義APIクライアント。
 */
/**
 * EN: User group administration and assignment API client.
 * JA: ユーザーグループ管理および所属割り当てAPIクライアント。
 */
export const groupApi = {
  list: () => api.get('/groups'),
  get: (id: string) => api.get(`/groups/${id}`),
  create: (data: any) => api.post('/groups', data),
  update: (id: string, data: any) => api.patch(`/groups/${id}`, data),
  remove: (id: string) => api.delete(`/groups/${id}`),
  setMembers: (id: string, user_ids: string[]) => api.put(`/groups/${id}/members`, { user_ids }),
  setRoles: (id: string, role_ids: string[]) => api.put(`/groups/${id}/roles`, { role_ids }),
  listPermissionGrants: (id: string) => api.get(`/groups/${id}/permission-grants`),
  upsertPermissionGrant: (id: string, data: any) => api.post(`/groups/${id}/permission-grants`, data),
  deletePermissionGrant: (id: string, grantId: string) => api.delete(`/groups/${id}/permission-grants/${grantId}`),
}

/**
 * EN: Role delegation rules administration API client.
 * JA: 権限委任ルール管理APIクライアント。
 */
export const delegationApi = {
  list: () => api.get('/delegation/rules'),
  create: (data: any) => api.post('/delegation/rules', data),
  update: (id: string, data: any) => api.patch(`/delegation/rules/${id}`, data),
  remove: (id: string) => api.delete(`/delegation/rules/${id}`),
  mine: () => api.get('/delegation/rules/mine'),
}

export const roleApi = {
  list: () => api.get('/roles'),
  get: (id: string) => api.get(`/roles/${id}`),
  //  server_scope を同梱するとロール作成と同時に
  // 「アクセス可能なサーバー」も設定される (省略時は全サーバー許可)。
  create: (data: {
    name: string
    description?: string
    permission_keys?: string[]
    server_scope?: { allow_all: boolean; server_ids: string[] }
  }) =>
    api.post('/roles', data),
  update: (id: string, data: { name?: string; description?: string; permission_keys?: string[] }) =>
    api.patch(`/roles/${id}`, data),
  remove: (id: string) => api.delete(`/roles/${id}`),
  permissions: () => api.get('/roles/permissions/all'),
}

/**
 * EN: Server-scoped access control rules API client.
 * JA: サーバー単位アクセス制御スコープAPIクライアント。
 */
export const serverScopeApi = {
  my: () => api.get('/server-scope/my'),
  getRoleScope: (roleId: string) => api.get(`/roles/${roleId}/server-scope`),
  setRoleScope: (roleId: string, data: { allow_all: boolean; server_ids?: string[] }) =>
    api.put(`/roles/${roleId}/server-scope`, data),
}

export const auditApi = {
  // EN: Query paginated audit log entries with multi-axis filters (returns total count via X-Total-Count).
  // JA: 多軸フィルタとページネーション付きで監査ログを取得する（総件数は X-Total-Count ヘッダで返却）。
  list: (limit = 100, params: Record<string, string | number | undefined> = {}) =>
    api.get('/audit', { params: { limit, ...params } }),
  actions: () => api.get('/audit/actions'),
  exportLogs: (format: 'csv' | 'json', params: Record<string, string | number | undefined> = {}) =>
    api.get<Blob>('/audit/export', { params: { format, ...params }, responseType: 'blob' }),
}

/**
 * EN: Security settings API client (MFA, reauthentication, and session tokens).
 * JA: セキュリティ設定APIクライアント（MFA、再認証、セッション管理）。
 */
export const securityApi = {
  mfaStatus: () => api.get('/security/mfa/status'),
  mfaSetup: () => api.post('/security/mfa/setup'),
  mfaConfirm: (code: string) => api.post('/security/mfa/confirm', { code }),
  mfaDisable: (password: string, totp_code: string) =>
    api.post('/security/mfa/disable', { password, totp_code }),
  //  ログイン時の MFA 設定案内の再表示制御 (本人のみ)。
  // dismissed=true で非表示 / false で再表示 (セキュリティ設定画面のチェックボックス用)。
  mfaSetupDismissed: (dismissed: boolean) =>
    api.put('/security/mfa/setup-dismissed', { dismissed }),
  reauth: (password: string, totpCode?: string) =>
    api.post('/security/reauth', { password, totp_code: totpCode || undefined }),
  sessions: () => api.get('/security/sessions'),
  revokeSession: (jti: string) => api.delete(`/security/sessions/${jti}`),
  revokeOthers: () => api.post('/security/sessions/revoke-others'),
  revokeAllSessions: () => withReauth(() => api.post('/security/sessions/revoke-all')),
  recoveryCodesStatus: () => api.get('/security/mfa/recovery-codes/status'),
  regenerateRecoveryCodes: (password: string, totpCode?: string) =>
    api.post('/security/mfa/recovery-codes/regenerate', {
      password,
      totp_code: totpCode || undefined,
    }),
  //  管理者向け: 全ユーザーのアクティブセッション一覧 / 個別失効 (8)。
  // 管理者機能のため対象ユーザーの権限レベルによる制限は設けない。
  listAllSessions: (userId?: string) =>
    api.get('/security/sessions/all', { params: userId ? { user_id: userId } : {} }),
  revokeUserSession: (userId: string, jti: string) =>
    api.delete(`/security/sessions/all/${userId}/${jti}`),
}

/**
 * EN: Payload configuring isolated dry-run automation simulation and optional virtual overrides.
 * JA: 完全隔離ドライランのシミュレーション条件および任意の仮想上書きパラメータ。
 */
export interface AutomationDryRunPayload {
  bypass_conditions?: boolean
  simulated_now?: string | null
  mock_server_status?: 'running' | 'stopped' | 'starting' | 'stopping' | 'error' | 'crashed' | null
  mock_player_count?: number | null
  mock_tps?: number | null
  mock_maintenance_mode?: boolean | null
  mock_events?: string[]
  mock_event_value?: string
}

/**
 * EN: Per-condition leaf evaluation record emitted by dry-run diagnostics.
 * JA: ドライラン診断で出力される条件リーフ単位の個別評価結果レコード。
 */
export interface AutomationDryRunLeafTrace {
  index: number
  category: string
  kind: string
  operator: string
  expected: any
  expected2: any
  negate: boolean
  observed: any
  passed: boolean
  reasons: string[]
}

/**
 * EN: Simulated task execution step showing virtual status transition and masked preview details.
 * JA: 仮想状態遷移およびマスキング済みプレビュー詳細を含むタスクステップ仮想実行結果。
 */
export interface AutomationDryRunTaskStep {
  task_type: string
  label: string
  server_id: string | null
  status: string
  ok: boolean
  skipped: boolean
  message: string
  status_before: string
  status_after: string
  clock_before: string
  clock_after: string
  os_power_simulated: 'os_reboot' | 'os_shutdown' | null
  preview: Record<string, any>
  task: Record<string, any>
}

/**
 * EN: Whether one registered event would have fired in the simulation.
 * JA: 登録イベント 1 件がシミュレーション上で発火するかの判定結果。
 */
export interface AutomationDryRunEventTrace {
  id: string
  kind: string
  target_server_id: string
  matched: boolean
  observed_at: string | null
  reasons: string[]
}

/**
 * EN: Diagnostic trace of a simulated automation, split into When, If, and execution controls.
 * JA: When・If・実行制御に分けた、オートメーションのシミュレーション診断結果。
 */
export interface AutomationDryRunResponse {
  ok: boolean
  dry_run: boolean
  side_effects_guaranteed_zero: boolean
  profile_id: string
  profile_name: string
  server_id: string | null
  server_name: string | null
  group_name?: string | null
  is_enabled: boolean
  bypass_conditions: boolean
  effective_now: string
  applied_overrides: Record<string, any>
  referenced_server_ids: string[]
  trigger_check:
    | { type: 'event'; passed: boolean; events: AutomationDryRunEventTrace[] }
    | { type: 'schedule'; passed: boolean; kind: string; cron_expr: string; timezone: string; next_runs: string[] }
  condition_check: { passed: boolean; reasons: string[]; leaf_traces: AutomationDryRunLeafTrace[] }
  control_check: {
    passed: boolean
    reasons: string[]
    require_confirmation: boolean
    exclusive_group: string
    exclusive_owner: string | null
    runs_in_period: number
    max_runs_per_period: number
    period_seconds: number
  }
  would_execute: boolean
  pipeline_aborted: boolean
  initial_server_status: string
  final_virtual_server_status: string
  os_power_state: string
  os_reboot_count: number
  runtime_snapshot: Record<string, any>
  task_steps: AutomationDryRunTaskStep[]
}

/**
 * EN: Where automations belong: a server by its ID, a server group, or SectorTail as a whole when left out.
 * JA: オートメーションの所属先。サーバーは ID、サーバーグループは { groupId } で指定し、省略すると SectorTail 全体を表す。
 */
export type AutomationScope = string | { groupId: string } | undefined

const scopeParams = (scope: AutomationScope) =>
  typeof scope === 'string' ? { server_id: scope } : scope ? { group_id: scope.groupId } : {}
const inScope = (scope: AutomationScope) => ({ params: scopeParams(scope) })

export const automationApi = {
  list: (scope?: AutomationScope) => api.get<Automation[]>('/automations', inScope(scope)),
  // EN: Requests that let an automation erase a world are answered with a reauthentication challenge.
  // JA: オートメーションによるワールドの消去につながる要求には、再認証が求められる。
  create: (data: AutomationPayload, scope?: AutomationScope) =>
    withReauth(() => api.post<Automation>('/automations', data, inScope(scope))),
  update: (id: string, data: AutomationPayload) =>
    withReauth(() => api.patch<Automation>(`/automations/${id}`, data)),
  remove: (id: string) => api.delete(`/automations/${id}`),
  toggle: (id: string) => withReauth(() => api.patch(`/automations/${id}/toggle`)),
  duplicate: (id: string) => withReauth(() => api.post<Automation>(`/automations/${id}/duplicate`)),
  exportJson: (id: string) => api.get(`/automations/${id}/export`),
  importJson: (data: Record<string, unknown>, scope?: AutomationScope) =>
    withReauth(() => api.post<Automation>('/automations/import', data, inScope(scope))),
  runNow: (
    id: string,
    options: { run_mode?: 'normal' | 'manual' | 'test_safe'; bypass_conditions?: boolean } = {},
  ) =>
    withReauth(() =>
      api.post(`/automations/${id}/run-now`, {
        run_mode: options.run_mode ?? 'manual',
        bypass_conditions: options.bypass_conditions ?? false,
      }),
    ),
  dryRun: (id: string, payload: AutomationDryRunPayload = {}) =>
    api.post<AutomationDryRunResponse>(`/automations/${id}/dry-run`, payload),
  dryRunDraft: (
    payload: Omit<AutomationPayload, 'notification_center_mode'> & {
      server_id: string | null
      group_id: string | null
      dry_run: AutomationDryRunPayload
    },
  ) => api.post<AutomationDryRunResponse>('/automations/dry-run/draft', payload),
  definitions: () => api.get<AutomationDefinitions>('/automations/definitions'),
  cronPreview: (payload: {
    cron?: string
    seconds?: string
    year?: string
    timezone?: string
    fields?: any
    count?: number
  }) => api.post('/automations/cron/preview', payload),
  preview: (
    payload: AutomationDefinition & { tasks?: Partial<AutomationTaskItem>[]; server_id?: string | null; count?: number },
  ) => api.post<AutomationPreview>('/automations/preview', payload),
  executions: (scope?: AutomationScope, limit = 50) =>
    api.get('/automations/executions', { params: { ...scopeParams(scope), limit } }),
  automationExecutions: (id: string, limit = 50) =>
    api.get(`/automations/${id}/executions`, { params: { limit } }),
  listConfirmations: (scope?: AutomationScope, status?: string) =>
    api.get('/automations/confirmations', { params: { ...scopeParams(scope), status } }),
  approveConfirmation: (confirmationId: string) =>
    withReauth(() => api.post(`/automations/confirmations/${encodeURIComponent(confirmationId)}/approve`)),
  rejectConfirmation: (confirmationId: string) =>
    api.post(`/automations/confirmations/${encodeURIComponent(confirmationId)}/reject`),
}

/**
 * EN: Server-to-server file transfer operations API client.
 * JA: サーバー間ファイル転送操作APIクライアント。
 */
export const transferApi = {
  transfer: (data: {
    source_server_id: string
    destination_server_id: string
    paths: string[]
    destination_dir: string
    operation: 'copy' | 'move'
    conflict_strategy: 'overwrite_delete' | 'overwrite' | 'skip'
  }) => api.post('/transfer', data),
  eligibleServers: () => api.get('/transfer/eligible-servers'),
  checkConflicts: (data: {
    destination_server_id: string
    destination_dir: string
    names: string[]
    source_server_id?: string
  }) => api.post('/transfer/conflicts', data),
}

export const javaApi = {
  installed: () => api.get('/java/installed'),
  download: (version: number) => api.post(`/java/download/${version}`, { version }),
  delete: (version: string) => api.delete(`/java/${encodeURIComponent(version)}`),
  required: (mc_version: string, server_type?: string) =>
    api.get('/java/required', {
      params: server_type ? { mc_version, server_type } : { mc_version },
    }),
}

export const discordApi = {
  startBot: (serverId: string) => api.post(`/discord/${serverId}/start`),
  stopBot: (serverId: string) => api.post(`/discord/${serverId}/stop`),
  notify: (serverId: string, message: string) => api.post(`/discord/${serverId}/notify`, { message }),
  status: (serverId: string) => api.get(`/discord/${serverId}/status`),
  webhookTest: (serverId: string, webhookUrl: string) => api.post(`/discord/${serverId}/webhook-test`, { webhook_url: webhookUrl }),
}

export const discordCredentialsApi = {
  listGlobal: (kind?: 'webhook' | 'bot') =>
    api.get('/discord/credentials', { params: kind ? { kind } : {} }),
  createGlobal: (data: any) => api.post('/discord/credentials', data),
  updateGlobal: (credentialId: string, data: any) =>
    api.patch(`/discord/credentials/${credentialId}`, data),
  deleteGlobal: (credentialId: string) =>
    api.delete(`/discord/credentials/${credentialId}`),
  inheritGlobal: (credentialId: string, data: any) =>
    api.post(`/discord/credentials/${credentialId}/inherit`, data),

  listServer: (serverId: string, kind?: 'webhook' | 'bot') =>
    api.get(`/servers/${serverId}/discord/credentials`, { params: kind ? { kind } : {} }),
  createServer: (serverId: string, data: any) =>
    api.post(`/servers/${serverId}/discord/credentials`, data),
  updateServer: (serverId: string, credentialId: string, data: any) =>
    api.patch(`/servers/${serverId}/discord/credentials/${credentialId}`, data),
  deleteServer: (serverId: string, credentialId: string) =>
    api.delete(`/servers/${serverId}/discord/credentials/${credentialId}`),
  inheritServer: (serverId: string, credentialId: string, data: any) =>
    api.post(`/servers/${serverId}/discord/credentials/${credentialId}/inherit`, data),

  testGlobal: (credentialId: string, data: { channel_id?: string } = {}) =>
    api.post(`/discord/credentials/${credentialId}/test`, data),
  testServer: (serverId: string, credentialId: string, data: { channel_id?: string } = {}) =>
    api.post(`/servers/${serverId}/discord/credentials/${credentialId}/test`, data),

  listForTask: (params: { server_id?: string; kind?: 'webhook' | 'bot' } = {}) =>
    api.get('/discord/credentials/for-task', { params }),
}

export const discordTemplatesApi = {
  listPlaceholders: () => api.get('/discord/placeholders'),
  listGlobal: (params: { category?: string; server_id?: string; include_builtin?: boolean } = {}) =>
    api.get('/discord/templates', { params }),
  createGlobal: (data: any) => api.post('/discord/templates', data),
  updateGlobal: (templateId: string, data: any) =>
    api.put(`/discord/templates/${templateId}`, data),
  deleteGlobal: (templateId: string) =>
    api.delete(`/discord/templates/${templateId}`),
  listServer: (serverId: string, params: { category?: string; include_builtin?: boolean } = {}) =>
    api.get(`/servers/${serverId}/discord/templates`, { params }),
  createServer: (serverId: string, data: any) =>
    api.post(`/servers/${serverId}/discord/templates`, data),
  updateServer: (serverId: string, templateId: string, data: any) =>
    api.put(`/servers/${serverId}/discord/templates/${templateId}`, data),
  deleteServer: (serverId: string, templateId: string) =>
    api.delete(`/servers/${serverId}/discord/templates/${templateId}`),
}

export const sftpApi = {
  status: () => api.get('/sftp/status'),
  restart: () => api.post('/sftp/restart'),
}

export const settingsApi = {
  get: () => api.get('/settings'),
  update: (data: any) => api.patch('/settings', data),
  timezones: () => api.get('/settings/timezones'),
  /** EN: Settings that only .env can change, with the reason. JA: .env でだけ変えられる設定と、その理由。 */
  getEnv: () => api.get('/settings/env'),
  /** EN: Settings that start from .env and can be changed here. JA: .env を初期値とし、ここから変えられる設定。 */
  getRuntime: () => api.get('/settings/runtime'),
  updateRuntime: (data: { values: Record<string, string | number | boolean>; reset: string[] }) =>
    withReauth(() => api.patch('/settings/runtime', data)),
  //  OAuth クライアント設定 (client_secret のバックエンド金庫)
  listOauthClients: () => api.get('/settings/oauth-clients'),
  saveOauthClient: (data: { provider: string; client_id: string; client_secret?: string }) =>
    withReauth(() => api.post('/settings/oauth-clients', data)),
  deleteOauthClient: (provider: string) =>
    withReauth(() => api.delete(`/settings/oauth-clients/${provider}`)),
}

export const languageApi = {
  list: () => api.get('/i18n/languages'),
  upload: (file: File) => { const form = new FormData(); form.append('file', file); return api.post('/i18n/upload', form, { headers: { 'Content-Type': 'multipart/form-data' } }) },
  download: (code: string) => api.get(`/i18n/${code}/download`, { responseType: 'blob' }),
  remove: (code: string) => api.delete(`/i18n/${code}`),
}

export const notificationApi = {
  list: (params: any) => api.get('/notifications', { params }),
  export: (params: any) => api.get('/notifications/export', { params, responseType: 'blob' }),
  markRead: (id: string) => api.post(`/notifications/${encodeURIComponent(id)}/read`),
  markAllRead: () => api.post('/notifications/read-all'),
  delete: (id: string) => api.delete<{ id: string; deleted: boolean }>(`/notifications/${encodeURIComponent(id)}`),
  clearFinished: (params?: { type?: string; status?: string; server_id?: string; keyword?: string }) =>
    api.delete<{ deleted: number }>('/notifications', { params }),
}

// ────────────────────────────────────────────────────────────
// システム更新・オフラインZIP手動更新・ロールバック API
// ────────────────────────────────────────────────────────────

export async function checkSystemUpdate(
  force = false,
  options?: { silent?: boolean },
): Promise<SystemUpdateCheckResponse> {
  const res = await api.get<SystemUpdateCheckResponse>('/system/update/check', {
    params: force ? { force: true } : undefined,
    skipErrorLog: Boolean(options?.silent),
  })
  return res.data
}

export async function getSystemUpdateStatus(
  options?: { silent?: boolean },
): Promise<SystemUpdateJobStatus> {
  const res = await api.get<SystemUpdateJobStatus>('/system/update/status', {
    skipErrorLog: options?.silent ?? true,
  })
  return res.data
}

export async function applySystemUpdate(options?: {
  stop_running_servers?: boolean
}): Promise<SystemUpdateStartResponse> {
  const res = await withReauth(() =>
    api.post<SystemUpdateStartResponse>('/system/update/apply', {
      stop_running_servers: Boolean(options?.stop_running_servers),
    }),
  )
  return res.data
}

export async function inspectSystemUpdateZip(
  file: File,
): Promise<SystemUpdateZipInspectResponse> {
  const form = new FormData()
  form.append('file', file)
  const res = await api.post<SystemUpdateZipInspectResponse>('/system/update/inspect-zip', form, {
    timeout: 120000,
    suppressErrorStatuses: [400, 409, 413, 422],
  })
  const raw = res.data
  return {
    ...raw,
    valid: raw.valid ?? true,
    size_bytes: typeof raw.size_bytes === 'number' ? raw.size_bytes : (raw.file_size ?? file.size),
  }
}

export async function applySystemUpdateZip(payload: {
  upload_token: string
  stop_running_servers?: boolean
}): Promise<SystemUpdateStartResponse> {
  const res = await withReauth(() =>
    api.post<SystemUpdateStartResponse>('/system/update/apply-zip', {
      upload_token: payload.upload_token,
      stop_running_servers: Boolean(payload.stop_running_servers),
    }),
  )
  return res.data
}

export async function rollbackSystemUpdate(options?: {
  restore_db?: boolean
  stop_running_servers?: boolean
}): Promise<SystemUpdateStartResponse> {
  const res = await withReauth(() =>
    api.post<SystemUpdateStartResponse>('/system/update/rollback', {
      restore_db: options?.restore_db ?? true,
      stop_running_servers: options?.stop_running_servers ?? true,
    }),
  )
  return res.data
}

export async function checkSystemHealth(): Promise<SystemHealthResponse> {
  // CORS allow_headers 制限に抵触しないよう非標準/非Safelistリクエストヘッダーは送らず、
  // クエリパラメータ (_t) とバックエンド側の Cache-Control: no-store で確実にキャッシュ回避する。
  const res = await api.get<SystemHealthResponse>('/system/health', {
    params: { _t: Date.now() },
    timeout: 4000,
    skipErrorLog: true,
  })
  return res.data
}

export const systemUpdateApi = {
  check: checkSystemUpdate,
  status: getSystemUpdateStatus,
  apply: applySystemUpdate,
  inspectZip: inspectSystemUpdateZip,
  applyZip: applySystemUpdateZip,
  rollback: rollbackSystemUpdate,
  health: checkSystemHealth,
}

export interface AdminLogFileItem {
  filename: string
  category: string
  size_bytes: number
  modified_at: string
}

export interface AdminLogTailResponse {
  filename: string
  lines: string[]
  line_count: number
  size_bytes: number
}

export interface AdminLogArchiveEntry {
  name: string
  size_bytes: number
  compressed_bytes: number
}

export interface AdminLogArchiveEntriesResponse {
  filename: string
  entries: AdminLogArchiveEntry[]
}

export interface AdminLogArchiveTailResponse extends AdminLogTailResponse {
  entry: string | null
  entries: AdminLogArchiveEntry[]
}

export interface AdminLogSettings {
  log_level: string
  log_retention_days: number
  log_max_bytes: number
}

export const adminLogsApi = {
  list: (category?: string) =>
    api.get<{ files: AdminLogFileItem[] }>('/admin/logs', {
      params: category ? { category } : undefined,
    }),
  tail: (filename: string, lines = 200) =>
    api.get<AdminLogTailResponse>('/admin/logs/tail', {
      params: { filename, lines },
    }),
  archiveEntries: (filename: string) =>
    api.get<AdminLogArchiveEntriesResponse>('/admin/logs/archive/entries', {
      params: { filename },
    }),
  archiveTail: (filename: string, params?: { entry?: string; lines?: number }) =>
    api.get<AdminLogArchiveTailResponse>('/admin/logs/archive/tail', {
      params: {
        filename,
        ...(params?.entry ? { entry: params.entry } : {}),
        lines: params?.lines ?? 200,
      },
    }),
  downloadArchiveEntry: (filename: string, entry: string) =>
    api.get<Blob>('/admin/logs/archive/raw', {
      params: { filename, entry },
      responseType: 'blob',
      timeout: 120000,
    }),
  download: (params?: { format?: 'zip' | 'raw'; filename?: string; max_files?: number }) =>
    api.get<Blob>('/admin/logs/download', {
      params,
      responseType: 'blob',
      timeout: 120000,
    }),
  getSettings: () => api.get<AdminLogSettings>('/admin/logs/settings'),
  updateSettings: (payload: Partial<AdminLogSettings>) =>
    api.patch<AdminLogSettings>('/admin/logs/settings', payload),
}

export const dashboardApi = {
  getLayout: () => api.get<DashboardLayoutResponse>('/dashboard/layout'),
  saveLayout: (payload: { items?: DashboardLayoutItem[]; preset?: DashboardPresetId }) =>
    api.put<DashboardLayoutResponse>('/dashboard/layout', payload),
  overview: (widgets?: string[], digestSince?: string) =>
    api.get<DashboardOverview>('/dashboard/overview', {
      params: {
        ...(widgets && widgets.length > 0 && { widgets: widgets.join(',') }),
        ...(digestSince && { digest_since: digestSince }),
      },
    }),
}

export default api
export { networkApi } from '@/lib/api/network'
export { eventsApi, buildEventsWsUrl } from '@/lib/api/events'
