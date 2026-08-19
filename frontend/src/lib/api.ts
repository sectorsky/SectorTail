import axios from 'axios'
import Cookies from 'js-cookie'

/**
 * API ベース URL の解決ロジック (HTTPS / nginx Proxy Manager 対応)
 *
 * 解決優先度:
 *   1. `NEXT_PUBLIC_API_URL` が明示指定されていれば必ずそれを使う (CI / Docker compose 等)。
 *   2. SSR 中 (window 未定義) は localhost:11443 にフォールバック。
 *   3. ブラウザで HTTPS で開かれている場合 (nginx Proxy Manager 等のリバースプロキシ配下を想定)
 *      → 同一オリジンを使う。
 *   4. それ以外 (HTTP / localhost 開発 / ローカル IP) は `http://<hostname>:11443`。
 */
export function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  if (typeof window === 'undefined') return 'http://localhost:11443'
  if (window.location.protocol === 'https:') return window.location.origin
  return `${window.location.protocol}//${window.location.hostname}:11443`
}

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
  // [今回追加] サーバー単位のリアルタイム状態 (CPU / メモリ / 稼働時間 / 最終起動日時)。
  // 既存の status() と同じエンドポイントだが、詳細画面のポーリング用途であることを
  // 明示するためのエイリアス。
  getStatus: (id: string) => api.get(`/servers/${id}/status`),
  getMcVersions: () => api.get('/servers/mc-versions'),
  getFabricVersions: (mcVersion: string) => api.get(`/servers/fabric-versions?mc_version=${mcVersion}`),
  // NeoForge: バージョン一覧を一括取得 (MC バージョンごとのグルーピングを backend が返す)
  getNeoForgeVersions: () => api.get('/servers/neoforge-versions'),
  systemInfo: () => api.get('/servers/system/info'),
  broadcast: (id: string, message: string) => api.post(`/servers/${id}/broadcast`, { message }),
  // [改修①] 起動コマンドプレビュー生成。設定画面で編集中の値から
  // 実際の起動コマンドラインをリアルタイム表示するために使用する (読み取り専用)。
  launchPreview: (id: string, data: any) => api.post(`/servers/${id}/launch-preview`, data),
}

/**
 * [今回追加] サーバー単位のユーザー定義タグ管理 API。
 *
 * - listForServer: そのサーバーに付与された手動タグの一覧を取得する。
 * - create / update / remove: サーバー設定画面のタグ管理 UI から呼ばれる。
 * - listAll: 全サーバーに付与された手動タグの「ユニーク名一覧」。
 *   管理者用グローバルスケジューラーで対象サーバータグ候補を集める用途で使う。
 */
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
  cancelJob: (serverId: string, notifId: string) => api.post(`/backup/${serverId}/jobs/${notifId}/cancel`),
  list: (serverId: string, options: { checkExistence?: boolean } = {}) =>
    api.get(`/backup/${serverId}/list`, {
      params: options.checkExistence ? { check_existence: true } : undefined,
    }),
  checkSource: (
    serverId: string,
    body: {
      profile_id?: string
      path?: string
      name?: string
      format?: string
      source: any
    },
  ) => api.post(`/backup/${serverId}/check-source`, body),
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
  // [今回拡張] 検索 (q) / フィルタ (role, status) / 並び替え (sort_by, sort_dir) に対応。
  list: (params: any = {}) => api.get('/users/', { params }),
  create: (data: any) => api.post('/users/', data),
  update: (id: string, data: any) => api.patch(`/users/${id}`, data),
  delete: (id: string) => api.delete(`/users/${id}`),
  updateMyLanguage: (language_preference: string) => api.patch('/users/me/language', { language_preference }),
  // [今回追加] 自分自身のパスワード変更。成功すると全セッションが失効する。
  changeMyPassword: (data: { current_password: string; new_password: string }) =>
    api.post('/users/me/password', data),
  // [今回追加] 管理者による他ユーザーのパスワード変更。
  resetPassword: (id: string, new_password: string) =>
    api.post(`/users/${id}/password`, { new_password }),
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
  definitions: () => api.get('/scheduler/definitions'),
  cronPreview: (payload: {
    cron?: string
    seconds?: string
    year?: string
    timezone?: string
    fields?: any
    count?: number
  }) => api.post('/scheduler/cron/preview', payload),
  preview: (payload: {
    trigger_type?: string
    trigger_config: string
    server_id?: string | null
    count?: number
  }) => api.post('/scheduler/preview', payload),
  runNow: (profileId: string) => api.post(`/scheduler/profiles/${profileId}/run-now`),
  pushEvent: (payload: { kind: string; value?: any; server_id?: string; metadata?: any }) =>
    api.post('/scheduler/events', payload),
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

// [第3回追加] Discord 資格情報セット API クライアント。
// 全体設定 (scope="global") / サーバー単位 (scope="server") の両方を扱う。
// レスポンス内に平文機密値は含まれず、has_secret フラグのみが返る。
export const discordCredentialsApi = {
  // 全体設定
  listGlobal: (kind?: 'webhook' | 'bot') =>
    api.get('/discord/credentials', { params: kind ? { kind } : {} }),
  createGlobal: (data: any) => api.post('/discord/credentials', data),
  updateGlobal: (credentialId: string, data: any) =>
    api.patch(`/discord/credentials/${credentialId}`, data),
  deleteGlobal: (credentialId: string) =>
    api.delete(`/discord/credentials/${credentialId}`),
  inheritGlobal: (credentialId: string, data: any) =>
    api.post(`/discord/credentials/${credentialId}/inherit`, data),

  // サーバー単位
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

  // タスクフォーム選択肢用 (全体設定 + サーバー専用のマージ一覧)
  listForTask: (params: { server_id?: string; kind?: 'webhook' | 'bot' } = {}) =>
    api.get('/discord/credentials/for-task', { params }),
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
