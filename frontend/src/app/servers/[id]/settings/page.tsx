'use client'
/**
 * サーバー単体の設定画面。
 *
 * [今回修正]
 *  ・「タグ管理」セクションを追加し、サーバーごとに手動タグの新規追加 /
 *    編集 / 削除ができるようにする。
 *  ・既存の「サーバー作成時に自動でタグを作る機能」(server_type / status を
 *    自動タグとして扱う層) は壊さず、ServerTagManager 側で読み取り専用の
 *    「自動タグ」グループとして表示する。
 *  ・追加したユーザー定義タグはスケジューラの対象/除外サーバータグ候補に
 *    そのまま反映される (バックエンド共通)。
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import BackButton from '@/components/BackButton'
import ServerTagManager from '@/components/server/ServerTagManager'
import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'
import { serverApi, discordApi, serverIconApi, javaApi } from '@/lib/api'
import { MinecraftServer, JavaRuntime } from '@/types'
import { isProxyServerType } from '@/lib/serverTypes'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import MotdField from '@/components/server/MotdField'
import {
  decodeMotdFromProperties, encodeMotdForProperties,
  validateBedrockServerName, normalizeBedrockServerName,
} from '@/lib/motd'
import { Save, Bell, Globe, Zap, Trash2, KeyRound, RefreshCw, Coffee, AlertTriangle } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
// [今回追加] サーバー設定の変更権限 (server.settings.write) による UI 表示制御。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'

function getRecommendedJava(mcVersion: string, serverType: string): number {
  const stype = (serverType || '').toLowerCase()
  if (stype === 'bedrock') return 25
  const clean = (mcVersion || '').trim()
  if (!clean || clean.toLowerCase() === 'latest') return 21
  const parts = clean.split('.').map(p => {
    const m = p.match(/^\d+/)
    return m ? parseInt(m[0], 10) : 0
  })
  const minor = parts[1] ?? 0
  const patch = parts[2] ?? 0
  if (minor >= 21) return 21
  if (minor === 20 && patch >= 5) return 21
  if (minor >= 18) return 17
  if (minor === 17) return 16
  return 8
}

export default function ServerSettingsPage() {
  const { t } = useI18n()
  const params   = useParams()
  const serverId = params.id as string
  const [server,        setServer]        = useState<MinecraftServer | null>(null)
  const [installedJavas, setInstalledJavas] = useState<JavaRuntime[]>([])
  // [今回追加] 設定変更権限。最終強制はバックエンド API (server.update) が行う。
  // [改修①] サーバー依存権限は対象サーバー単位で評価し、個別 deny をロールより優先。
  const { hasServerPermission } = useAuth()
  const canWriteSettings = hasServerPermission(PERM.SERVER_SETTINGS_WRITE, serverId)
  const [loading,       setLoading]       = useState(true)
  const [saving,        setSaving]        = useState(false)
  const [showDelete,    setShowDelete]    = useState(false)
  const [deleteFiles,   setDeleteFiles]   = useState(false)
  const [deleteConfirm, setDeleteConfirm] = useState('')
  const [form, setForm] = useState({
    display_name: '',
    server_type: 'vanilla',
    motd: '',
    // [改修①] ポート番号を設定画面からも変更可能にする。
    // 保存時にバックエンドが server.properties へ即時同期する。
    port: '',
    // [改修④] サブポート (Bedrock=server-portv6 / Java=query.port)。
    // 空欄は「自動 (Bedrock=port+1 / Java=port と同値)」を意味する。
    port_secondary: '',
    max_memory: '2G', min_memory: '1G', jvm_args: '',
    // [改修①] 起動ファイル名 (Java=jar名 / Bedrock=実行ファイル名)。
    launch_file: '',
    java_version: '',
    auto_restart: false, metrics_retention_days: '',
    discord_bot_token: '', discord_channel_id: '', dynmap_url: '',
    // [TSK-06/TSK-02] RCON 連携設定 (Java 版のみ)。既定は無効 (false) に統一
    rcon_enabled: false,
    rcon_port: '',
  })
  // [TSK-06] RCON パスワード設定済みフラグ (ServerOut.rcon_password_set) と再生成中状態
  const [rconPasswordSet, setRconPasswordSet] = useState(false)
  const [rconRegenerating, setRconRegenerating] = useState(false)
  const [webhookUrl, setWebhookUrl] = useState('')

  // [改修①] 起動コマンドプレビュー。
  // 設定項目 (起動ファイル名 / 最大・最小メモリ / JVM引数) の修正に合わせて
  // デバウンス付きでバックエンドにプレビュー生成を問い合わせ、
  // 実際に使用されるコマンドラインをリアルタイム表示する。
  const [launchPreview, setLaunchPreview] = useState('')
  // [改修①-2] 起動ファイルの実在フラグ。バックエンドのプレビュー API が
  // 実起動と同一ロジックで判定した結果 (notes.launch_file_exists) を保持し、
  // 存在しないファイル名が入力されている場合に警告を表示する。
  const [launchFileExists, setLaunchFileExists] = useState(true)
  useEffect(() => {
    if (!server) return
    const timer = setTimeout(async () => {
      try {
        const res = await serverApi.launchPreview(serverId, {
          server_type: form.server_type || server.server_type,
          launch_file: form.launch_file,
          jar_file: server.jar_file,
          min_memory: form.min_memory,
          max_memory: form.max_memory,
          jvm_args: form.jvm_args,
          java_version: form.java_version || undefined,
        })
        setLaunchPreview(res.data?.command || '')
        // notes.launch_file_exists が明示的に false のときのみ警告対象とする
        // (未返却の旧バックエンド互換 = 警告を出さない)。
        setLaunchFileExists(res.data?.notes?.launch_file_exists !== false)
      } catch { /* プレビュー生成失敗時は表示を更新しない (保存自体は可能) */ }
    }, 300)
    return () => clearTimeout(timer)
  }, [server, serverId, form.server_type, form.launch_file, form.min_memory, form.max_memory, form.jvm_args, form.java_version])

  const load = useCallback(async () => {
    try {
      const res = await serverApi.get(serverId)
      const s   = res.data as MinecraftServer
      setServer(s)
      setForm({
        display_name: s.display_name,
        server_type: s.server_type || 'vanilla',
        // [今回改修] DB/API の値は保存形式 (Java=§/\n/必要に応じ\uXXXX) のため、
        // UI 内部表現 (§ 記法 + 実改行 + 非 ASCII そのまま) へデコードして表示する。
        // Bedrock の場合は server-name (単一行) として正規化する。
        motd: decodeMotdFromProperties(s.motd || '', s.server_type),
        port: String(s.port),
        // [改修④] 未設定 (null/undefined) は空欄 (= 自動) として表示する。
        port_secondary: s.port_secondary != null ? String(s.port_secondary) : '',
        max_memory: s.max_memory, min_memory: s.min_memory,
        jvm_args: s.jvm_args, auto_restart: s.auto_restart,
        metrics_retention_days: s.metrics_retention_days != null ? String(s.metrics_retention_days) : '',
        // [改修①] 起動ファイル名。旧データ (未設定) は jar_file を初期値とする。
        launch_file: s.launch_file || s.jar_file || '',
        java_version: s.java_version || '',
        discord_bot_token: '', discord_channel_id: s.discord_channel_id,
        dynmap_url: s.dynmap_url,
        // [TSK-06] RCON 設定 (Java 版のみ)。パスワード本体は API から返らない。
        // [TSK-02] 値未取得時は false 扱い (既定 OFF 方針)
        rcon_enabled: (s as any).rcon_enabled === true,
        rcon_port: (s as any).rcon_port != null ? String((s as any).rcon_port) : '',
      })
      setRconPasswordSet(Boolean((s as any).rcon_password_set))
    } catch { toast.error(t('server_settings.fetch_error')) }
    finally   { setLoading(false) }
  }, [serverId, t])

  useEffect(() => { load() }, [load])

  useEffect(() => {
    javaApi.installed().then(res => {
      setInstalledJavas(res.data?.javas || [])
    }).catch(() => {
      setInstalledJavas([])
    })
  }, [])

  const save = async () => {
    if (!server) return
    const effectiveType = (form.server_type || server.server_type || 'vanilla').toLowerCase()
    const isBedrock = effectiveType === 'bedrock'
    const isProxy = isProxyServerType(effectiveType)
    setSaving(true)
    try {
      const payload: any = { ...form, server_type: effectiveType }
      payload.metrics_retention_days = payload.metrics_retention_days ? Number(payload.metrics_retention_days) : 0
      if (!payload.discord_bot_token) delete payload.discord_bot_token

      // [改修①] ポート番号の検証と数値変換。
      // バックエンド側で server.properties
      // (server-port / Java は query.port / Bedrock は server-portv6)
      // へ即時同期される。
      // [改修③] 「server.properties に反映しました」の追加通知は出さない。
      const newPort = parseInt(String(form.port), 10)
      if (!form.port || !Number.isFinite(newPort)) {
        delete payload.port
      } else if (newPort < 1 || newPort > 65535) {
        toast.error(t('server_settings.port_invalid'))
        setSaving(false)
        return
      } else {
        payload.port = newPort
      }

      // [改修④] サブポート (Bedrock=server-portv6 / Java=query.port) の検証。
      // 空欄は「未設定 (自動)」として payload から除外する。
      if (!form.port_secondary || isProxy) {
        delete payload.port_secondary
      } else {
        const newSecondary = parseInt(String(form.port_secondary), 10)
        if (!Number.isFinite(newSecondary) || newSecondary < 1 || newSecondary > 65535) {
          toast.error(t('server_settings.port_invalid'))
          setSaving(false)
          return
        }
        payload.port_secondary = newSecondary
      }

      // [改修②] Forge / NeoForge は起動ファイル名を持たないため (argfile / run.sh で起動)、
      // launch_file は送信しない。
      const isModded = effectiveType === 'forge' || effectiveType === 'neoforge'
      if (isModded) {
        delete payload.launch_file
      } else {
        // [改修①] 起動ファイル名の簡易バリデーション (パス区切り・トラバーサル禁止)。
        // 最終的な検証はバックエンド側でも行う (二重防御)。
        const lf = String(form.launch_file || '').trim()
        if (lf && lf !== lf.replace(/\\/g, '/').split('/').pop()) {
          toast.error(t('server_settings.launch_file_invalid'))
          setSaving(false)
          return
        }
        payload.launch_file = lf
      }

      // [TSK-06] RCON 設定 (Java 版のみ)。Bedrock / プロキシでは送信しない。
      if (isBedrock || isProxy) {
        delete payload.rcon_enabled
        delete payload.rcon_port
      } else {
        payload.rcon_enabled = Boolean(form.rcon_enabled)
        if (!form.rcon_port) {
          delete payload.rcon_port
        } else {
          const rp = parseInt(String(form.rcon_port), 10)
          if (!Number.isFinite(rp) || rp < 1 || rp > 65535) {
            toast.error(t('server_settings.port_invalid'))
            setSaving(false)
            return
          }
          if (rp === Number(form.port) || (form.port_secondary && rp === Number(form.port_secondary))) {
            toast.error(t('api.servers.rcon_port_in_use', { port: rp }))
            setSaving(false)
            return
          }
          payload.rcon_port = rp
        }
      }

      // [今回改修] MOTD / server-name のバリデーションと保存形式への変換。
      if (isBedrock) {
        const nameErr = validateBedrockServerName(form.motd)
        if (nameErr) {
          toast.error(t(nameErr))
          setSaving(false)
          return
        }
        payload.motd = normalizeBedrockServerName(form.motd)
      } else if (isProxy) {
        delete payload.motd
      } else {
        payload.motd = encodeMotdForProperties(form.motd, effectiveType, server.mc_version)
      }

      if (isBedrock) {
        payload.java_version = null
      } else {
        payload.java_version = form.java_version ? form.java_version.trim() : null
      }

      await serverApi.update(serverId, payload)
      toast.success(t('server_settings.save_success'))
      // [TSK-06] RCON 設定変更時は「再起動後に有効」の旨を通知する
      if (!isBedrock && !isProxy && ('rcon_enabled' in payload || 'rcon_port' in payload)) {
        toast(t('servers.settings.rcon_restart_note'))
      }
      await load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('server_settings.save_error'), t))
    }
    finally   { setSaving(false) }
  }

  const handleDelete = async () => {
    if (deleteConfirm !== server?.name) {
      toast.error(t('server_settings.danger_confirm_error', { name: server?.name || '' }))
      return
    }
    try {
      await serverApi.delete(serverId, deleteFiles)
      toast.success(t('server_settings.danger_delete_success'))
      window.location.href = '/servers'
    } catch { toast.error(t('server_settings.danger_delete_error')) }
  }

  // [今回改修] Webhook テスト送信は共通 API クライアント (discordApi.webhookTest) を使う。
  // 従来は fetch + document.cookie の直接パースでハードコードされており、
  // Axios インターセプタ (認証トークン自動付与 / 401 時の再認証制御) の恩恵を
  // 受けられず、トークン切れ時に予期せぬ挙動となる問題があった。
  // [TSK-06] RCON パスワード再生成 (再認証 withReauth は api 層で処理される)。
  const regenerateRcon = async () => {
    if (rconRegenerating) return
    setRconRegenerating(true)
    try {
      await serverApi.regenerateRcon(serverId)
      toast.success(t('api.servers.rcon_regenerated'))
      setRconPasswordSet(true)
    } catch (e) {
      toast.error(extractErrorMessage(e, t('server_settings.save_error'), t))
    } finally {
      setRconRegenerating(false)
    }
  }

  const testWebhook = async () => {
    if (!webhookUrl) return
    try {
      await discordApi.webhookTest(serverId, webhookUrl)
      toast.success(t('server_settings.webhook_test_success'))
    } catch {
      toast.error(t('server_settings.webhook_test_error'))
    }
  }

  const INPUT_CLS = 'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white'

  // [今回追加] 自動タグ表示用の値 (server_type / status)。
  //   ServerTagManager に表示専用で渡す。空文字は除外。
  const autoTags = useMemo<string[]>(() => {
    if (!server) return []
    const out: string[] = []
    if (server.server_type) out.push(String(server.server_type))
    if (server.status) out.push(String(server.status))
    return Array.from(new Set(out))
  }, [server])

  const effectiveServerType = (form.server_type || server?.server_type || 'vanilla').toLowerCase()
  const isBedrockType = effectiveServerType === 'bedrock'
  const isProxyType = isProxyServerType(effectiveServerType)

  const recommendedMajor = useMemo(() => {
    if (!server) return null
    return getRecommendedJava(server.mc_version, effectiveServerType)
  }, [server, effectiveServerType])

  const isCustomJavaMissing = useMemo(() => {
    if (!form.java_version) return false
    return !installedJavas.some(j => j.version === form.java_version || String(j.major) === form.java_version)
  }, [form.java_version, installedJavas])

  // [改修①] 他のサーバー単位ページと表示形式を統一するため、タイトル生成に
  // i18n キー common.server_page_title ("{server} - {page}") を使用する。
  const pageTitle = server
    ? t('common.server_page_title', { server: server.display_name || server.name, page: t('server_settings.title') })
    : t('server_settings.title')

  if (loading) return <AppLayout requiredPermission="server.settings.read" title={t('server_settings.title')}><LoadingSpinner className="py-20" /></AppLayout>
  if (!server) return <AppLayout requiredPermission="server.settings.read" title={t('server_settings.title')}><div className="text-center py-20 text-red-400">{t('server_settings.not_found')}</div></AppLayout>

  return (
    <AppLayout requiredPermission="server.settings.read" title={pageTitle}>
      <div className="max-w-2xl space-y-6">
        <BackButton serverId={serverId} />

        {/* 基本設定 */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Zap size={20} className="text-pastel-blue" /> {t('server_settings.basic_title')}
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.display_name')}</label>
              <input value={form.display_name} onChange={e => setForm(f => ({ ...f, display_name: e.target.value }))} className={INPUT_CLS} />
            </div>
            <div>
              <ServerCategoryAppSelector
                value={effectiveServerType}
                onChange={(nextType) => setForm(f => ({ ...f, server_type: nextType }))}
                disabled={!canWriteSettings}
                categoryLabelKey="server_settings.server_category"
                applicationLabelKey="server_settings.server_application"
                variant="settings"
              />
              <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
                {t('server_settings.server_application_hint')}
              </p>
            </div>
            {!isProxyType && (
              <MotdField
                serverType={effectiveServerType}
                mcVersion={server.mc_version}
                value={form.motd}
                onChange={v => setForm(f => ({ ...f, motd: v }))}
                inputClassName={INPUT_CLS}
              />
            )}
            <div className={isBedrockType ? 'grid grid-cols-2 gap-3' : ''}>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {isBedrockType ? t('server_settings.port_ipv4') : t('server_settings.port')}
                </label>
                <input type="number" min={1} max={65535} value={form.port}
                  onChange={e => setForm(f => ({ ...f, port: e.target.value }))}
                  className={INPUT_CLS + ' font-mono'} />
                <p className="text-xs text-gray-400 mt-1">{t('server_settings.port_hint')}</p>
              </div>
              {isBedrockType && (
                <div>
                  <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.port_ipv6')}</label>
                  <input type="number" min={1} max={65535} value={form.port_secondary}
                    onChange={e => setForm(f => ({ ...f, port_secondary: e.target.value }))}
                    placeholder={t('server_settings.port_auto_placeholder')}
                    className={INPUT_CLS + ' font-mono'} />
                  <p className="text-xs text-gray-400 mt-1">{t('server_settings.port_ipv6_hint')}</p>
                </div>
              )}
            </div>
            {!isBedrockType && !isProxyType && (
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.query_port')}</label>
                <input type="number" min={1} max={65535} value={form.port_secondary}
                  onChange={e => setForm(f => ({ ...f, port_secondary: e.target.value }))}
                  placeholder={t('server_settings.port_auto_placeholder')}
                  className={INPUT_CLS + ' font-mono'} />
                <p className="text-xs text-gray-400 mt-1">{t('server_settings.query_port_hint')}</p>
              </div>
            )}
            {effectiveServerType !== 'forge' && effectiveServerType !== 'neoforge' && (
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.launch_file')}</label>
                <input value={form.launch_file} onChange={e => setForm(f => ({ ...f, launch_file: e.target.value }))}
                  placeholder={isBedrockType
                    ? t('server_settings.launch_file_placeholder_bedrock')
                    : t('server_settings.launch_file_placeholder_java')}
                  className={INPUT_CLS + ' font-mono text-sm'} />
                <p className="text-xs text-gray-400 mt-1">{isBedrockType
                  ? t('server_settings.launch_file_hint_bedrock')
                  : t('server_settings.launch_file_hint_java')}</p>
              </div>
            )}
            {!isBedrockType && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.max_memory')}</label>
                    <input value={form.max_memory} onChange={e => setForm(f => ({ ...f, max_memory: e.target.value }))} placeholder="4G" className={INPUT_CLS + ' font-mono'} />
                  </div>
                  <div>
                    <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.min_memory')}</label>
                    <input value={form.min_memory} onChange={e => setForm(f => ({ ...f, min_memory: e.target.value }))} placeholder="1G" className={INPUT_CLS + ' font-mono'} />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.jvm_args')}</label>
                  <input value={form.jvm_args} onChange={e => setForm(f => ({ ...f, jvm_args: e.target.value }))}
                    placeholder={t('server_settings.jvm_placeholder')} className={INPUT_CLS + ' font-mono text-sm'} />
                </div>
                <div>
                  <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1 flex items-center gap-1.5">
                    <Coffee size={16} className="text-pastel-pink" />
                    <span>{t('server_settings.java_version')}</span>
                  </label>
                  <select
                    value={form.java_version}
                    onChange={e => setForm(f => ({ ...f, java_version: e.target.value }))}
                    disabled={!canWriteSettings}
                    className={INPUT_CLS + ' font-medium'}
                  >
                    <option value="">
                      {recommendedMajor
                        ? t('server_settings.java_version_auto', { major: recommendedMajor })
                        : t('server_settings.java_version_auto_plain')}
                    </option>
                    {installedJavas.map((j, idx) => (
                      <option key={`${j.version}-${idx}`} value={j.version}>
                        Java {j.major ?? j.version} ({j.version})
                      </option>
                    ))}
                    {isCustomJavaMissing && (
                      <option value={form.java_version}>
                        Java {form.java_version} ({t('common.unknown')})
                      </option>
                    )}
                  </select>
                  {isCustomJavaMissing && (
                    <div className="mt-2 p-3 rounded-xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 text-xs text-amber-700 dark:text-amber-300 space-y-1">
                      <div className="flex items-start gap-1.5 font-semibold">
                        <AlertTriangle size={14} className="shrink-0 mt-0.5" />
                        <span>{t('server_settings.java_version_missing_warning', { version: form.java_version })}</span>
                      </div>
                      <div>
                        <Link href="/admin/java" className="underline hover:text-amber-800 dark:hover:text-amber-200">
                          {t('server_settings.java_manage_link')} →
                        </Link>
                      </div>
                    </div>
                  )}
                  <p className="text-xs text-gray-400 mt-1">{t('server_settings.java_version_hint')}</p>
                </div>
              </>
            )}
            {/* [改修①] 起動コマンドプレビュー (リアルタイム反映・読み取り専用)
                [改修①-2] バックエンドが実起動と同一ロジックで生成したコマンドを
                表示し、起動ファイルが実在しない場合は警告を表示する。 */}
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.launch_preview_title')}</label>
              <div className="w-full px-4 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border bg-gray-50 dark:bg-dream-bg font-mono text-xs text-gray-700 dark:text-gray-200 break-all select-all">{launchPreview || '…'}</div>
              {/* [改修①-2] 起動ファイル不在の警告 (i18n 対応) */}
              {!launchFileExists && (
                <p className="text-xs text-red-500 font-semibold mt-1">
                  {t('server_settings.launch_file_missing_warning', { file: (form.launch_file || '').trim() })}
                </p>
              )}
              <p className="text-xs text-gray-400 mt-1">{t('server_settings.launch_preview_hint')}</p>
            </div>
            <div className="flex items-center gap-3">
              <input type="checkbox" id="auto-restart" checked={form.auto_restart}
                onChange={e => setForm(f => ({ ...f, auto_restart: e.target.checked }))} className="w-4 h-4 accent-blue-400" />
              <label htmlFor="auto-restart" className="text-sm font-bold text-gray-700 dark:text-white">{t('server_settings.auto_restart')}</label>
            </div>
          </div>
        </div>

        {/* [今回追加] タグ管理 */}
        <ServerTagManager serverId={serverId} autoTags={autoTags} />

        {/* [TSK-06] RCON 連携 (Java サーバーのみ。Bedrock / プロキシは注記のみ表示) */}
        {isBedrockType || isProxyType ? (
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-2 flex items-center gap-2">
              <KeyRound size={20} className="text-pastel-blue" /> {t('servers.settings.rcon_section')}
            </h2>
            <p className="text-sm text-gray-500 dark:text-gray-400">
              {isBedrockType
                ? t('servers.settings.rcon_bedrock_unavailable')
                : t('servers.settings.rcon_proxy_unavailable')}
            </p>
          </div>
        ) : (
          <div className="card-puffy p-6">
            <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
              <KeyRound size={20} className="text-pastel-blue" /> {t('servers.settings.rcon_section')}
            </h2>
            <div className="space-y-4">
              <div className="flex items-center gap-3">
                <input type="checkbox" id="rcon-enabled" checked={form.rcon_enabled}
                  onChange={e => setForm(f => ({ ...f, rcon_enabled: e.target.checked }))}
                  className="w-4 h-4 accent-blue-400" />
                <label htmlFor="rcon-enabled" className="text-sm font-bold text-gray-700 dark:text-white">
                  {t('servers.settings.rcon_enabled')}
                </label>
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('servers.settings.rcon_port')}
                </label>
                <input type="number" min={1} max={65535} value={form.rcon_port}
                  onChange={e => setForm(f => ({ ...f, rcon_port: e.target.value }))}
                  placeholder="25575" className={INPUT_CLS + ' font-mono'} />
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('servers.settings.rcon_password')}
                </label>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-mono text-gray-500 flex-1">
                    {rconPasswordSet ? '••••••••' : '—'}
                  </span>
                  <button type="button" onClick={regenerateRcon} disabled={rconRegenerating}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl btn-puffy text-gray-700 font-bold text-xs disabled:opacity-50">
                    <RefreshCw size={12} className={rconRegenerating ? 'animate-spin' : ''} />
                    {t('servers.settings.rcon_regenerate')}
                  </button>
                </div>
                <p className="text-xs text-gray-400 mt-1">{t('servers.settings.rcon_note_plain')}</p>
                <p className="text-xs text-amber-500 mt-0.5">{t('servers.settings.rcon_restart_note')}</p>
              </div>
            </div>
          </div>
        )}

        {/* Discord */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Bell size={20} className="text-pastel-pink" /> {t('server_settings.discord_title')}
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.discord_bot_token')}</label>
              <input type="password" value={form.discord_bot_token}
                onChange={e => setForm(f => ({ ...f, discord_bot_token: e.target.value }))}
                placeholder={t('server_settings.discord_bot_placeholder')}
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm" />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.discord_channel')}</label>
              <input value={form.discord_channel_id} onChange={e => setForm(f => ({ ...f, discord_channel_id: e.target.value }))}
                placeholder="123456789012345678"
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono" />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.discord_webhook')}</label>
              <div className="flex gap-2">
                <input value={webhookUrl} onChange={e => setWebhookUrl(e.target.value)}
                  placeholder="https://discord.com/api/webhooks/..."
                  className="flex-1 px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm" />
                <button onClick={testWebhook} className="px-4 py-2 btn-puffy btn-puffy-pink text-gray-700 font-bold text-sm rounded-2xl">{t('server_settings.webhook_test')}</button>
              </div>
            </div>
          </div>
        </div>

        {/* [第3回追加] Discord 資格情報セット (サーバー単位) */}
        <div className="card-puffy p-6">
          <DiscordCredentialsPanel scope="server" serverId={serverId} />
        </div>

        {/* Dynmap */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Globe size={20} className="text-pastel-blue" /> {t('server_settings.dynmap_title')}
          </h2>
          <div>
            <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">{t('server_settings.dynmap_url')}</label>
            <input value={form.dynmap_url} onChange={e => setForm(f => ({ ...f, dynmap_url: e.target.value }))}
              placeholder="http://your-server:8123" className={INPUT_CLS} />
            {form.dynmap_url && (
              <a href={form.dynmap_url} target="_blank" rel="noopener noreferrer"
                className="text-xs text-blue-400 hover:underline mt-1 inline-block">{t('server_settings.dynmap_open')}</a>
            )}
          </div>
        </div>

        <div className="card-puffy p-6 space-y-3">
          <h2 className="font-black text-gray-800 dark:text-white text-xl">{t('server_settings.icon_title')}</h2>
          <p className="text-sm text-gray-500">{t('server_settings.icon_hint')}</p>
          <input type="file" accept="image/png" onChange={async e => { const f=e.target.files?.[0]; if (!f) return; if (f.type !== 'image/png' || f.size > 128*1024) { toast.error(t('server_settings.icon_invalid')); return } const img=new Image(); img.onload=async () => { if (img.width!==64 || img.height!==64) { toast.error(t('server_settings.icon_invalid')); return } try { await serverIconApi.upload(serverId,f); toast.success(t('server_settings.icon_uploaded')) } catch { toast.error(t('server_settings.icon_failed')) } }; img.src=URL.createObjectURL(f) }} />
          <button type="button" onClick={async () => { try { await serverIconApi.remove(serverId); toast.success(t('server_settings.icon_deleted')) } catch { toast.error(t('server_settings.icon_failed')) } }} className="px-4 py-2 rounded-2xl border">{t('server_settings.icon_delete')}</button>
        </div>
        <div className="card-puffy p-6 space-y-3">
          <label className="font-bold">{t('server_settings.metrics_retention_days')}</label>
          <input type="number" min="0" max="36500" value={form.metrics_retention_days} onChange={e=>setForm({...form, metrics_retention_days:e.target.value})} className={INPUT_CLS} />
          <p className="text-xs text-gray-500">{t('server_settings.metrics_retention_hint')}</p>
        </div>

        {/* 保存 */}
        {/* [今回追加] 保存ボタンは server.settings.write 権限保持時のみ表示 */}
        {canWriteSettings && (
          <button onClick={save} disabled={saving}
            className="btn-puffy w-full py-4 text-gray-700 font-black text-lg flex items-center justify-center gap-2 disabled:opacity-50">
            <Save size={20} />
            {saving ? t('server_settings.saving') : t('server_settings.save_btn')}
          </button>
        )}

        {/* 危険ゾーン */}
        <div className="card-puffy p-6 border-2 border-red-200 dark:border-red-900">
          <h2 className="font-black text-red-500 text-xl mb-4 flex items-center gap-2">
            <Trash2 size={20} /> {t('server_settings.danger_title')}
          </h2>
          {!showDelete ? (
            <button onClick={() => setShowDelete(true)} className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl">
              {t('server_settings.danger_delete_btn')}
            </button>
          ) : (
            <div className="space-y-4">
              <p className="text-sm text-red-500 font-semibold">{t('server_settings.danger_warning')}</p>
              <div className="flex items-center gap-3">
                <input type="checkbox" id="delete-files" checked={deleteFiles}
                  onChange={e => setDeleteFiles(e.target.checked)} className="w-4 h-4 accent-red-400" />
                <label htmlFor="delete-files" className="text-sm font-bold text-red-500">{t('server_settings.danger_delete_files')}</label>
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('server_settings.danger_confirm_label', { name: server.name })}
                </label>
                <input value={deleteConfirm} onChange={e => setDeleteConfirm(e.target.value)} placeholder={server.name}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-red-300 dark:border-red-800 dark:bg-dream-surface dark:text-white focus:outline-none focus:border-red-500 bg-white" />
              </div>
              <div className="flex gap-3">
                <button onClick={handleDelete} disabled={deleteConfirm !== server.name}
                  className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl disabled:opacity-50">{t('server_settings.danger_execute')}</button>
                <button onClick={() => { setShowDelete(false); setDeleteConfirm('') }}
                  className="px-6 py-3 rounded-2xl border-2 border-gray-300 text-gray-600 font-bold hover:bg-gray-50">{t('server_settings.danger_cancel')}</button>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
