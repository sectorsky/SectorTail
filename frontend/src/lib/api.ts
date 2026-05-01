import axios from 'axios'
import Cookies from 'js-cookie'

/**
 * API ベース URL の解決ロジック (HTTPS / nginx Proxy Manager 対応)
 *
 * 解決優先度:
 *   1. `NEXT_PUBLIC_API_URL` が明示指定されていれば必ずそれを使う (CI / Docker compose 等)。
 *   2. SSR 中 (window 未定義) は localhost:11443 にフォールバック。
 *   3. ブラウザで HTTPS で開かれている場合 (nginx Proxy Manager 等のリバースプロキシ配下を想定)
 *      → 同一オリジンを使う ( `https://example.com` )。
 *      Next.js の `rewrites()` または PM 側の location 設定で `/api/*` がバックエンドへ
 *      転送されている前提とする。これによりポート 11443 を直接公開しなくても済む。
 *      旧実装は HTTPS でも `https://<host>:11443` を使ってしまい、PM が転送しないため
 *      i18n フェッチもログイン POST も全部失敗 ( = ログイン画面で翻訳キーがそのまま出る /
 *      ログインできない ) という症状を起こしていた。
 *   4. それ以外 (HTTP / localhost 開発 / ローカル IP) はこれまで通り
 *      `http://<hostname>:11443` を使う。Next.js の dev サーバ (3000) と
 *      バックエンド (11443) を別ポートで起動する開発スタイルを壊さないため。
 *
 * **重要 (regression \u9632\u6b62)**:
 *   localhost / \u30ed\u30fc\u30ab\u30eb IP / HTTP \u958b\u767a\u74b0\u5883 \u30fb HTTPS (nginx PM \u914d\u4e0b) \u306e\n *   3 \u7cfb\u7d71\u3059\u3079\u3066\u3067 \u52d5\u4f5c\u3057\u306a\u3051\u308c\u3070\u306a\u3089\u306a\u3044\u3002
 */
export function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  if (typeof window === 'undefined') return 'http://localhost:11443'
  // HTTPS 配下 (= リバースプロキシ運用) は同一オリジンを使う。
  if (window.location.protocol === 'https:') return window.location.origin
  // HTTP 開発環境 / localhost / ローカル IP では旧来通り 11443 を直接叩く。
  return `${window.location.protocol}//${window.location.hostname}:11443`
}

/**
 * WebSocket ベース URL の解決。
 *   - HTTPS 配下 → 同一オリジン (`wss://example.com`)
 *   - HTTP 開発 → `ws://<hostname>:11443`
 */
export function getWsBase(): string {
  if (typeof window === 'undefined') return 'ws://localhost:11443'
  if (process.env.NEXT_PUBLIC_API_URL) {
    return process.env.NEXT_PUBLIC_API_URL.replace(/^http/, 'ws')
  }
  if (window.location.protocol === 'https:') {
    return `wss://${window.location.host}`
  }
  return `ws://${window.location.hostname}:11443`
}

const API_BASE = getApiBase()

/**
 * Cookie 共通オプション。
 *   - HTTPS 配下では `secure` を立てる。
 *   - HTTP 開発環境では立てない (立てると localhost で cookie が落ちて regress する)。
 *   - sameSite は 'lax' で同一サイト POST/GET には付き、外部サイトからの強制リクエストには付かない。
 *     (CSRF 対策上、フロントとバックエンドが同一オリジンに揃った HTTPS 環境では実質これで十分)
 */
function cookieOptions(): Cookies.CookieAttributes {
  const isHttps =
    typeof window !== 'undefined' && window.location.protocol === 'https:'
  return {
    expires: 1,
    sameSite: 'lax',
    secure: isHttps,
    path: '/',
  }
}

const api = axios.create({
  baseURL: `${API_BASE}/api`,
  timeout: 30000,
})

api.interceptors.request.use((config) => {
  const token = Cookies.get('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      Cookies.remove('token', { path: '/' })
      if (typeof window !== 'undefined' && !window.location.pathname.includes('/')) {
        window.location.href = '/'
      }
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
  me: () => api.get('/auth/me'),
  logout: () => api.post('/auth/logout'),
}

/**
 * ログイン直後に呼ぶ。HTTPS 環境では `secure` 付きで cookie を保存し、
 * HTTP 開発環境では `secure` 無しで保存する。
 */
export function setAuthCookie(token: string) {
  Cookies.set('token', token, cookieOptions())
}

export function clearAuthCookie() {
  Cookies.remove('token', { path: '/' })
}

export const serverApi = {
  list: () => api.get('/servers/'),
  get: (id: string) => api.get(`/servers/${id}`),
  create: (data: any) => api.post('/servers/', data),
  update: (id: string, data: any) => api.patch(`/servers/${id}`, data),
  delete: (id: string, deleteFiles = false) => api.delete(`/servers/${id}`, { params: { delete_files: deleteFiles } }),
  start: (id: string) => api.post(`/servers/${id}/start`),
  stop: (id: string) => api.post(`/servers/${id}/stop`),
  restart: (id: string) => api.post(`/servers/${id}/restart`),
  forceKill: (id: string) => api.post(`/servers/${id}/force-kill`),
  acceptEula: (id: string) => api.post(`/servers/${id}/eula`),
  downloadJar: (id: string) => api.post(`/servers/${id}/download-jar`),
  status: (id: string) => api.get(`/servers/${id}/status`),
  getMcVersions: () => api.get('/servers/mc-versions'),
  getFabricVersions: (mcVersion: string) => api.get(`/servers/fabric-versions?mc_version=${mcVersion}`),
  systemInfo: () => api.get('/servers/system/info'),
  broadcast: (id: string, message: string) => api.post(`/servers/${id}/broadcast`, { message }),
}

export const consoleApi = {
  sendCommand: (id: string, command: string) => api.post(`/console/${id}/command`, { command }),
  getLogs: (id: string, lines = 200) => api.get(`/console/${id}/logs`, { params: { lines } }),
  clearLogs: (id: string) => api.delete(`/console/${id}/logs`),
}

export const fileApi = {
  list: (serverId: string, path = '') => api.get(`/files/${serverId}/list`, { params: { path } }),
  read: (serverId: string, path: string) => api.get(`/files/${serverId}/read`, { params: { path } }),
  write: (serverId: string, path: string, content: string) => api.post(`/files/${serverId}/write`, { path, content }),
  delete: (serverId: string, path: string) => api.delete(`/files/${serverId}/delete`, { params: { path } }),
  move: (serverId: string, src: string, dst: string) => api.post(`/files/${serverId}/move`, { src, dst }),
  copy: (serverId: string, src: string, dst: string) => api.post(`/files/${serverId}/copy`, { src, dst }),
  mkdir: (serverId: string, path: string) => api.post(`/files/${serverId}/mkdir`, { path }),
  upload: (serverId: string, file: File, path = '') => {
    const form = new FormData()
    form.append('file', file)
    return api.post(`/files/${serverId}/upload`, form, { params: { path } })
  },
  // 修正 (HTTPS 対応): ダウンロード URL も getApiBase() を使うことで HTTPS 同一オリジンに揃える。
  downloadUrl: (serverId: string, path: string) =>
    `${getApiBase()}/api/files/${serverId}/download?path=${encodeURIComponent(path)}&token=${Cookies.get('token') || ''}`,
  rename: (serverId: string, oldPath: string, newName: string) => api.post(`/files/${serverId}/rename`, { old_path: oldPath, new_name: newName }),
  compress: (serverId: string, paths: string[], destName: string) => api.post(`/files/${serverId}/compress`, { paths, dest_name: destName }),
  extract: (serverId: string, path: string) => api.post(`/files/${serverId}/extract`, { path }),
  batchDelete: (serverId: string, paths: string[]) => api.post(`/files/${serverId}/batch-delete`, { paths }),
  batchMove: (serverId: string, paths: string[], dstDir: string) => api.post(`/files/${serverId}/batch-move`, { paths, dst_dir: dstDir }),
  batchCopy: (serverId: string, paths: string[], dstDir: string) => api.post(`/files/${serverId}/batch-copy`, { paths, dst_dir: dstDir }),
  batchDownload: (serverId: string, paths: string[]) => api.post(`/files/${serverId}/batch-download`, { paths }, { responseType: 'blob' }),
}

export const backupApi = {
  listProfiles: (serverId: string) => api.get(`/backup/${serverId}/profiles`),
  createProfile: (serverId: string, data: any) => api.post(`/backup/${serverId}/profiles`, data),
  updateProfile: (serverId: string, profileId: string, data: any) => api.patch(`/backup/${serverId}/profiles/${profileId}`, data),
  deleteProfile: (serverId: string, profileId: string) => api.delete(`/backup/${serverId}/profiles/${profileId}`),
  runProfile: (serverId: string, profileId: string) => api.post(`/backup/${serverId}/profiles/${profileId}/run`),
  /**
   * 修正 (不具合 ⑧): 実行中バックアップジョブをキャンセルする。
   *   通知センターの「キャンセル」ボタンから呼ぶ。
   */
  cancelJob: (serverId: string, notifId: string) => api.post(`/backup/${serverId}/jobs/${notifId}/cancel`),
  list: (serverId: string) => api.get(`/backup/${serverId}/list`),
  /**
   * 不具合 ②③ (今回): プレビューもリストアも、保存先 (source) を指定できるように
   *   拡張した。省略時はローカル互換。
   */
  preview: (
    serverId: string,
    path: string,
    options: { profile_id?: string; source?: any } = {},
  ) => api.post(`/backup/${serverId}/preview`, {
    path,
    profile_id: options.profile_id,
    source: options.source,
  }),
  restore: (
    serverId: string,
    path: string,
    options: any = {},
    extra: { profile_id?: string; source?: any } = {},
  ) => api.post(`/backup/${serverId}/restore`, {
    path,
    options,
    profile_id: extra.profile_id,
    source: extra.source,
  }),
  /** 不具合 ④ (今回): リストア前のサーバー状態チェック */
  serverStatus: (serverId: string) => api.get(`/backup/${serverId}/server-status`),
  delete: (serverId: string, path: string) => api.delete(`/backup/${serverId}/delete`, { data: { path } }),
  upload: (serverId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return api.post(`/backup/${serverId}/upload`, form)
  },
  downloadStream: (serverId: string, path: string) =>
    api.get(`/backup/${serverId}/download`, { params: { path }, responseType: 'blob' }),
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
  /**
   * 修正 (不具合 ① / ②): 保存済み destination を「DB 上の真の credentials」で
   *   ブラウズする。フロントが masked credentials を送り続けると、
   *   `Authorization: Bearer ••••••••` で httpx が ASCII codec エラーを起こすため、
   *   保存済みプロファイルでは必ずこちらを使う。
   */
  browseSaved: (serverId: string, profileId: string, targetId: string, payload: any) =>
    api.post(`/backup/${serverId}/profiles/${profileId}/destinations/${targetId}/browse`, payload),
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
  online: (serverId: string) => api.get(`/players/${serverId}/online`),
  whitelist: (serverId: string) => api.get(`/players/${serverId}/whitelist`),
  whitelistAdd: (serverId: string, player: string) => api.post(`/players/${serverId}/whitelist/add`, { player }),
  whitelistRemove: (serverId: string, player: string) => api.post(`/players/${serverId}/whitelist/remove`, { player }),
  banned: (serverId: string) => api.get(`/players/${serverId}/banned`),
  ban: (serverId: string, player: string, reason = '') => api.post(`/players/${serverId}/ban`, { player, reason }),
  unban: (serverId: string, player: string) => api.post(`/players/${serverId}/unban`, { player }),
  op: (serverId: string, player: string) => api.post(`/players/${serverId}/op`, { player }),
  deop: (serverId: string, player: string) => api.post(`/players/${serverId}/deop`, { player }),
  kick: (serverId: string, player: string, reason = '') => api.post(`/players/${serverId}/kick`, { player, reason }),
}

export const metricsApi = {
  get: (serverId: string, hours = 24) => api.get(`/metrics/${serverId}`, { params: { hours } }),
}

export const userApi = {
  list: () => api.get('/users/'),
  create: (data: any) => api.post('/users/', data),
  update: (id: string, data: any) => api.patch(`/users/${id}`, data),
  delete: (id: string) => api.delete(`/users/${id}`),
  updateMyLanguage: (language_preference: string) => api.patch('/users/me/language', { language_preference }),
}

export const auditApi = {
  list: (limit = 100) => api.get('/audit/', { params: { limit } }),
}

export const schedulerApi = {
  listProfiles: (serverId?: string) => api.get('/scheduler/profiles', { params: serverId ? { server_id: serverId } : {} }),
  createProfile: (data: any, serverId?: string) => api.post('/scheduler/profiles', data, { params: serverId ? { server_id: serverId } : {} }),
  updateProfile: (profileId: string, data: any) => api.patch(`/scheduler/profiles/${profileId}`, data),
  deleteProfile: (profileId: string) => api.delete(`/scheduler/profiles/${profileId}`),
  toggleProfile: (profileId: string) => api.patch(`/scheduler/profiles/${profileId}/toggle`),
}

export const transferApi = {
  transfer: (data: any) => api.post('/transfer/', data),
}

export const javaApi = {
  installed: () => api.get('/java/installed'),
  download: (version: number) => api.post('/java/download', { version }),
  required: (mc_version: string) => api.get('/java/required', { params: { mc_version } }),
}

export const discordApi = {
  startBot: (serverId: string) => api.post(`/discord/${serverId}/start`),
  stopBot: (serverId: string) => api.post(`/discord/${serverId}/stop`),
  notify: (serverId: string, message: string) => api.post(`/discord/${serverId}/notify`, { message }),
  status: (serverId: string) => api.get(`/discord/${serverId}/status`),
  webhookTest: (serverId: string, webhookUrl: string) => api.post(`/discord/${serverId}/webhook-test`, { webhook_url: webhookUrl }),
}

export const settingsApi = {
  get: () => api.get('/settings/'),
  update: (data: any) => api.patch('/settings/', data),
  timezones: () => api.get('/settings/timezones'),
}

export const modsApi = {
  modrinthSearch: (query: string, params: any = {}) => api.get('/mods/modrinth/search', { params: { query, ...params } }),
  modrinthVersions: (projectId: string, gameVersion = '') => api.get(`/mods/modrinth/${projectId}/versions`, { params: gameVersion ? { game_version: gameVersion } : {} }),
  modrinthInstall: (serverId: string, fileUrl: string, filename: string) => api.post(`/mods/modrinth/${serverId}/install`, { file_url: fileUrl, filename }),
  curseforgeSearch: (query: string, params: any = {}) => api.get('/mods/curseforge/search', { params: { query, ...params } }),
  curseforgeFiles: (modId: number, gameVersion = '') => api.get(`/mods/curseforge/${modId}/files`, { params: gameVersion ? { game_version: gameVersion } : {} }),
}

export const notificationApi = {
  list: (params: any) => api.get('/notifications/', { params }),
  export: (params: any) => api.get('/notifications/export', { params, responseType: 'blob' }),
}

export default api
