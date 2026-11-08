'use client'

/**
 * EN: Server instance settings page (/servers/[id]/settings) configuring runtime parameters, MOTD, Java, RCON, tags, icon, and Discord webhooks.
 * JA: サーバーインスタンス設定画面 (/servers/[id]/settings)。ランタイム設定、MOTD、Java環境、RCON、タグ、アイコン、Discord通知等を管理。
 */

import { useState, useEffect, useCallback, useMemo, useRef } from 'react'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import AppLayout from '@/components/layout/AppLayout'
import LoadingSpinner from '@/components/LoadingSpinner'
import BackButton from '@/components/BackButton'
import ServerTagManager from '@/components/server/ServerTagManager'
import ServerIcon from '@/components/server/ServerIcon'
import DiscordCredentialsPanel from '@/components/discord/DiscordCredentialsPanel'
import { serverApi, discordApi, serverIconApi, javaApi } from '@/lib/api'
import { MinecraftServer, JavaRuntime } from '@/types'
import {
  SUPPORTED_JAVA_LTS_VERSIONS,
  getRecommendedJava,
  isProxyServerType,
} from '@/lib/serverTypes'
import ServerCategoryAppSelector from '@/components/server/ServerCategoryAppSelector'
import MotdField from '@/components/server/MotdField'
import {
  decodeMotdFromProperties,
  encodeMotdForProperties,
  validateBedrockServerName,
  normalizeBedrockServerName,
} from '@/lib/motd'
import {
  Save,
  Bell,
  Globe,
  Zap,
  Trash2,
  KeyRound,
  RefreshCw,
  Coffee,
  AlertTriangle,
  FolderOpen,
  Upload,
  Image as ImageIcon,
} from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
// EN: Permission checks for modifying server settings (server.settings.write).
// JA: サーバー設定変更権限 (server.settings.write) の有無の判定。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'

/**
 * EN: Server settings page component.
 * JA: サーバー個別設定ページコンポーネント。
 */
export default function ServerSettingsPage() {
  const { t } = useI18n()
  const params = useParams()
  const serverId = params.id as string
  const [server, setServer] = useState<MinecraftServer | null>(null)
  const [allServers, setAllServers] = useState<MinecraftServer[]>([])
  const [installedJavas, setInstalledJavas] = useState<JavaRuntime[]>([])
  // EN: Evaluate server settings write permission (server.settings.write).
  // JA: サーバー設定変更権限 (server.settings.write) の評価。
  const { hasServerPermission } = useAuth()
  const canWriteSettings = hasServerPermission(PERM.SERVER_SETTINGS_WRITE, serverId)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [showDelete, setShowDelete] = useState(false)
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [deleteConfirm, setDeleteConfirm] = useState('')
  const [hasCustomIcon, setHasCustomIcon] = useState(false)
  const [iconRefreshKey, setIconRefreshKey] = useState(0)
  const [iconBusy, setIconBusy] = useState(false)
  const [selectedIconName, setSelectedIconName] = useState('')
  const iconInputRef = useRef<HTMLInputElement | null>(null)

  const [form, setForm] = useState({
    display_name: '',
    server_type: 'vanilla',
    motd: '',
    // EN: Primary port synchronized to server.properties upon saving.
    // JA: 保存時に server.properties へ即時同期されるプライマリポート番号。
    port: '',
    // EN: Secondary port (Bedrock=server-portv6 / Java=query.port). Blank indicates automatic assignment.
    // JA: サブポート (Bedrock=server-portv6 / Java=query.port)。空欄は自動設定を意味する。
    port_secondary: '',
    max_memory: '2G',
    min_memory: '1G',
    jvm_args: '',
    // EN: Startup executable or JAR filename in the server directory.
    // JA: サーバーディレクトリ内の起動ファイル名（Java=jar名 / Bedrock=実行ファイル名）。
    launch_file: '',
    java_version: '',
    auto_restart: false,
    metrics_retention_days: '',
    discord_bot_token: '',
    discord_channel_id: '',
    dynmap_url: '',
    // EN: RCON integration settings (Java Edition only, disabled by default).
    // JA: RCON連携設定（Java版のみ、既定は無効）。
    rcon_enabled: false,
    rcon_port: '',
  })
  // EN: RCON password presence flag (ServerOut.rcon_password_set) and regeneration busy state.
  // JA: RCONパスワード設定済みフラグ (ServerOut.rcon_password_set) と再生成処理中状態。
  const [rconPasswordSet, setRconPasswordSet] = useState(false)
  const [rconRegenerating, setRconRegenerating] = useState(false)
  const [webhookUrl, setWebhookUrl] = useState('')

  // EN: Debounced live preview of the generated server launch command and launch file existence state.
  // JA: 起動コマンドのデバウンス付きリアルタイムプレビューおよび起動ファイル存在状態。
  const [launchPreview, setLaunchPreview] = useState('')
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
        // EN: Treat as warning only if launch_file_exists is explicitly false.
        // JA: launch_file_exists が明示的に false の場合のみ警告対象とする。
        setLaunchFileExists(res.data?.notes?.launch_file_exists !== false)
      } catch {
        // EN: Suppress preview update on failure.
        // JA: プレビュー生成失敗時は表示更新をスキップ。
      }
    }, 300)
    return () => clearTimeout(timer)
  }, [
    server,
    serverId,
    form.server_type,
    form.launch_file,
    form.min_memory,
    form.max_memory,
    form.jvm_args,
    form.java_version,
  ])

  const load = useCallback(async () => {
    try {
      const res = await serverApi.get(serverId)
      const s = res.data as MinecraftServer
      setServer(s)
      setHasCustomIcon(Boolean(s.has_custom_icon))
      setForm({
        display_name: s.display_name,
        server_type: s.server_type || 'vanilla',
        // EN: Decode database-stored MOTD format into editor string for editing.
        // JA: 編集用にDB保存形式のMOTD文字列をエディタ用文字列へデコード。
        motd: decodeMotdFromProperties(s.motd || '', s.server_type),
        port: String(s.port),
        // EN: Display unset secondary port (null/undefined) as blank (automatic).
        // JA: 未設定 (null/undefined) のサブポートは空欄（自動）として表示する。
        port_secondary: s.port_secondary != null ? String(s.port_secondary) : '',
        max_memory: s.max_memory,
        min_memory: s.min_memory,
        jvm_args: s.jvm_args,
        auto_restart: s.auto_restart,
        metrics_retention_days: s.metrics_retention_days != null ? String(s.metrics_retention_days) : '',
        // EN: Startup file name initialized with jar_file if unset.
        // JA: 未設定の場合はjar_fileを初期値として起動ファイル名を設定。
        launch_file: s.launch_file || s.jar_file || '',
        java_version: s.java_version || '',
        discord_bot_token: '',
        discord_channel_id: s.discord_channel_id,
        dynmap_url: s.dynmap_url,
        // EN: RCON configuration (Java Edition only); raw password is never returned by the API.
        // JA: RCON設定（Java版のみ）。パスワード本体はAPIから返却されない。
        rcon_enabled: (s as any).rcon_enabled === true,
        rcon_port: (s as any).rcon_port != null ? String((s as any).rcon_port) : '',
      })
      setRconPasswordSet(Boolean((s as any).rcon_password_set))
      serverApi
        .list()
        .then((listRes) => setAllServers(Array.isArray(listRes.data) ? listRes.data : []))
        .catch(() => setAllServers([]))
    } catch {
      toast.error(t('server_settings.fetch_error'))
    } finally {
      setLoading(false)
    }
  }, [serverId, t])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    javaApi
      .installed()
      .then((res) => {
        setInstalledJavas(res.data?.javas || [])
      })
      .catch(() => {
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

      // EN: Validate and convert primary port to integer for backend synchronization.
      // JA: プライマリポート番号を検証し、バックエンド同期用に整数へ変換する。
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

      // EN: Validate secondary port; omit from payload when blank so backend uses automatic binding.
      // JA: サブポートを検証し、空欄の場合は自動バインドとしてペイロードから除外する。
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

      // EN: Forge and NeoForge launch via generated argfile/run scripts, so omit launch_file.
      // JA: Forge / NeoForge は argfile / run スクリプトで起動するため launch_file は送信しない。
      const isModded = effectiveType === 'forge' || effectiveType === 'neoforge'
      if (isModded) {
        delete payload.launch_file
      } else {
        // EN: Validate that launch_file does not contain path separators or traversal segments.
        // JA: 起動ファイル名にパス区切りやトラバーサルが含まれないことを検証する。
        const lf = String(form.launch_file || '').trim()
        if (lf && lf !== lf.replace(/\\/g, '/').split('/').pop()) {
          toast.error(t('server_settings.launch_file_invalid'))
          setSaving(false)
          return
        }
        payload.launch_file = lf
      }

      // EN: RCON settings apply only to standard Java Edition servers.
      // JA: RCON設定は標準Java版サーバーのみに適用し、Bedrockやプロキシでは除外する。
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

      // EN: Validate MOTD / server-name and convert to storage representation.
      // JA: MOTDおよびserver-nameの入力検証と保存形式への変換処理。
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
      // EN: Notify user that RCON changes take effect on the next server restart.
      // JA: RCON設定変更時は次回再起動後に有効になる旨を通知する。
      if (!isBedrock && !isProxy && ('rcon_enabled' in payload || 'rcon_port' in payload)) {
        toast(t('servers.settings.rcon_restart_note'))
      }
      await load()
    } catch (e) {
      toast.error(extractErrorMessage(e, t('server_settings.save_error'), t))
    } finally {
      setSaving(false)
    }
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
    } catch {
      toast.error(t('server_settings.danger_delete_error'))
    }
  }

  // EN: Regenerate RCON password via API requiring admin re-authentication.
  // JA: 管理者再認証を伴うRCONパスワード再生成API呼び出し。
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

  // EN: Validate and upload a 64x64 PNG server icon file, then immediately refresh the preview and enable deletion.
  // JA: 64x64 PNG サーバーアイコンを検証・アップロードし、即座にプレビュー更新と削除ボタンの有効化を行う。
  const handleIconFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    if (file.type !== 'image/png' || file.size > 128 * 1024) {
      toast.error(t('server_settings.icon_invalid'))
      return
    }
    const objectUrl = URL.createObjectURL(file)
    const img = new Image()
    img.onload = async () => {
      URL.revokeObjectURL(objectUrl)
      if (img.width !== 64 || img.height !== 64) {
        toast.error(t('server_settings.icon_invalid'))
        return
      }
      setIconBusy(true)
      try {
        await serverIconApi.upload(serverId, file)
        setSelectedIconName(file.name)
        setHasCustomIcon(true)
        setServer((prev) => (prev ? { ...prev, has_custom_icon: true } : prev))
        setIconRefreshKey((k) => k + 1)
        toast.success(t('server_settings.icon_uploaded'))
      } catch {
        toast.error(t('server_settings.icon_failed'))
      } finally {
        setIconBusy(false)
      }
    }
    img.onerror = () => {
      URL.revokeObjectURL(objectUrl)
      toast.error(t('server_settings.icon_invalid'))
    }
    img.src = objectUrl
  }

  // EN: Delete custom server-icon.png, immediately disable the delete button, and revert preview to the default icon.
  // JA: カスタム server-icon.png を削除し、削除ボタンの非活性化とデフォルトアイコンへのプレビュー復帰を即時反映する。
  const handleIconDelete = async () => {
    if (!hasCustomIcon || iconBusy || !canWriteSettings) return
    setIconBusy(true)
    try {
      await serverIconApi.remove(serverId)
      setHasCustomIcon(false)
      setSelectedIconName('')
      setServer((prev) => (prev ? { ...prev, has_custom_icon: false } : prev))
      setIconRefreshKey((k) => k + 1)
      toast.success(t('server_settings.icon_deleted'))
    } catch {
      toast.error(t('server_settings.icon_failed'))
    } finally {
      setIconBusy(false)
    }
  }

  const INPUT_CLS =
    'w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white'

  // EN: Metadata values passed to tag manager for displaying automatic read-only tags.
  // JA: 自動タグ表示用にタグマネージャーへ渡すメタデータ（サーバー種別・稼働状態）。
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

  // EN: Build deduplicated Java runtime options combining installed runtimes and supported LTS versions.
  // JA: インストール済みランタイムとサポート対象LTSバージョンを統合した重複のない選択肢リストを生成する。
  const javaSelectOptions = useMemo(() => {
    const options: { value: string; label: string }[] = []
    const seenValues = new Set<string>()
    const seenMajors = new Set<number>()

    for (const j of installedJavas) {
      const val = j.version || (j.major ? String(j.major) : '')
      if (!val || seenValues.has(val)) continue
      seenValues.add(val)
      if (typeof j.major === 'number') {
        seenMajors.add(j.major)
      }
      const ltsTag = j.major === 25 ? ` [${t('servers.java_latest_lts')}]` : ''
      const recTag = j.major && j.major === recommendedMajor ? ` — ${t('servers.java_recommended')}` : ''
      options.push({
        value: val,
        label: `Java ${j.major ?? j.version} (${j.version})${ltsTag}${recTag}`,
      })
    }

    for (const ver of SUPPORTED_JAVA_LTS_VERSIONS) {
      const strVal = String(ver)
      if (seenValues.has(strVal) || seenMajors.has(ver)) continue
      seenValues.add(strVal)
      const baseLabel =
        ver === 25
          ? t('java.option_lts_latest', { version: ver })
          : t('java.option_lts', { version: ver })
      const recTag = ver === recommendedMajor ? ` — ${t('servers.java_recommended')}` : ''
      options.push({
        value: strVal,
        label: `${baseLabel}${recTag}`,
      })
    }

    return options
  }, [installedJavas, recommendedMajor, t])

  const isCustomJavaMissing = useMemo(() => {
    if (!form.java_version) return false
    return !installedJavas.some(
      (j) => j.version === form.java_version || String(j.major) === form.java_version,
    )
  }, [form.java_version, installedJavas])

  // EN: Identify other managed servers sharing the same configured port to display a non-blocking warning.
  // JA: 他の管理対象サーバーとポート番号が重複している場合に非ブロッキング警告を表示するための一覧を算出する。
  const conflictingPortServerNames = useMemo<string[]>(() => {
    if (effectiveServerType === 'mc_xbox_broadcast') return []
    const trimmed = String(form.port || '').trim()
    if (!trimmed) return []
    const portNum = parseInt(trimmed, 10)
    if (!Number.isFinite(portNum) || portNum < 1 || portNum > 65535) return []
    return allServers
      .filter(
        (s) =>
          s.id !== serverId &&
          (s.server_type || '').toLowerCase() !== 'mc_xbox_broadcast' &&
          Number(s.port) === portNum,
      )
      .map((s) => s.display_name || s.name)
  }, [allServers, effectiveServerType, form.port, serverId])

  // EN: Format page header title consistently across server-scoped views using common.server_page_title.
  // JA: サーバー単位ページ間で統一されたタイトル形式 (common.server_page_title) を生成する。
  const pageTitle = server
    ? t('common.server_page_title', {
        server: server.display_name || server.name,
        page: t('server_settings.title'),
      })
    : t('server_settings.title')

  if (loading)
    return (
      <AppLayout requiredPermission="server.settings.read" title={t('server_settings.title')}>
        <LoadingSpinner className="py-20" />
      </AppLayout>
    )
  if (!server)
    return (
      <AppLayout requiredPermission="server.settings.read" title={t('server_settings.title')}>
        <div className="text-center py-20 text-red-400">{t('server_settings.not_found')}</div>
      </AppLayout>
    )

  return (
    <AppLayout requiredPermission="server.settings.read" title={pageTitle}>
      <div className="max-w-2xl space-y-6">
        <BackButton serverId={serverId} />

        {/* EN: General server configuration section. / JA: サーバー基本設定セクション。 */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Zap size={20} className="text-pastel-blue" /> {t('server_settings.basic_title')}
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.display_name')}
              </label>
              <input
                value={form.display_name}
                onChange={(e) => setForm((f) => ({ ...f, display_name: e.target.value }))}
                className={INPUT_CLS}
              />
            </div>
            <div>
              <ServerCategoryAppSelector
                value={effectiveServerType}
                onChange={(nextType) => setForm((f) => ({ ...f, server_type: nextType }))}
                disabled={!canWriteSettings}
                categoryLabelKey="server_settings.server_category"
                applicationLabelKey="server_settings.server_application"
                variant="settings"
              />
              <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
                {t('server_settings.server_application_hint')}
              </p>
            </div>
            {isProxyType && (
              <div className="flex items-start gap-3 p-4 rounded-2xl bg-pastel-blue/15 dark:bg-dream-surface border border-pastel-blue/30 dark:border-dream-border">
                <FolderOpen className="text-pastel-blue shrink-0 mt-0.5" size={20} />
                <div className="flex-1 text-xs text-gray-600 dark:text-gray-300 space-y-2">
                  <p className="font-bold text-gray-800 dark:text-white">
                    {t('servers.settings_proxy_config_notice')}
                  </p>
                  <div>
                    <Link
                      href={`/servers/${serverId}/files`}
                      className="inline-flex items-center gap-1.5 font-bold text-pastel-blue hover:underline"
                    >
                      <FolderOpen size={14} />
                      <span>{t('servers.go_to_files')}</span>
                    </Link>
                  </div>
                </div>
              </div>
            )}
            {!isProxyType && (
              <MotdField
                serverType={effectiveServerType}
                mcVersion={server.mc_version}
                value={form.motd}
                onChange={(v) => setForm((f) => ({ ...f, motd: v }))}
                inputClassName={INPUT_CLS}
              />
            )}
            <div className={isBedrockType ? 'grid grid-cols-2 gap-3' : ''}>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {isBedrockType ? t('server_settings.port_ipv4') : t('server_settings.port')}
                </label>
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={form.port}
                  onChange={(e) => setForm((f) => ({ ...f, port: e.target.value }))}
                  className={INPUT_CLS + ' font-mono'}
                />
                <p className="text-xs text-gray-400 mt-1">{t('server_settings.port_hint')}</p>
              </div>
              {isBedrockType && (
                <div>
                  <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                    {t('server_settings.port_ipv6')}
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={65535}
                    value={form.port_secondary}
                    onChange={(e) => setForm((f) => ({ ...f, port_secondary: e.target.value }))}
                    placeholder={t('server_settings.port_auto_placeholder')}
                    className={INPUT_CLS + ' font-mono'}
                  />
                  <p className="text-xs text-gray-400 mt-1">{t('server_settings.port_ipv6_hint')}</p>
                </div>
              )}
            </div>
            {conflictingPortServerNames.length > 0 && (
              <div className="p-3 rounded-xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 text-xs text-amber-700 dark:text-amber-300 flex items-start gap-1.5 font-semibold">
                <AlertTriangle size={14} className="shrink-0 mt-0.5" />
                <span>
                  {t('server_settings.port_duplicate_warning', {
                    port: String(form.port || '').trim(),
                    names: conflictingPortServerNames.join(', '),
                  })}
                </span>
              </div>
            )}
            {!isBedrockType && !isProxyType && (
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('server_settings.query_port')}
                </label>
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={form.port_secondary}
                  onChange={(e) => setForm((f) => ({ ...f, port_secondary: e.target.value }))}
                  placeholder={t('server_settings.port_auto_placeholder')}
                  className={INPUT_CLS + ' font-mono'}
                />
                <p className="text-xs text-gray-400 mt-1">{t('server_settings.query_port_hint')}</p>
              </div>
            )}
            {effectiveServerType !== 'forge' && effectiveServerType !== 'neoforge' && (
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('server_settings.launch_file')}
                </label>
                <input
                  value={form.launch_file}
                  onChange={(e) => setForm((f) => ({ ...f, launch_file: e.target.value }))}
                  placeholder={
                    isBedrockType
                      ? t('server_settings.launch_file_placeholder_bedrock')
                      : t('server_settings.launch_file_placeholder_java')
                  }
                  className={INPUT_CLS + ' font-mono text-sm'}
                />
                <p className="text-xs text-gray-400 mt-1">
                  {isBedrockType
                    ? t('server_settings.launch_file_hint_bedrock')
                    : t('server_settings.launch_file_hint_java')}
                </p>
              </div>
            )}
            {!isBedrockType && (
              <>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                      {t('server_settings.max_memory')}
                    </label>
                    <input
                      value={form.max_memory}
                      onChange={(e) => setForm((f) => ({ ...f, max_memory: e.target.value }))}
                      placeholder="4G"
                      className={INPUT_CLS + ' font-mono'}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                      {t('server_settings.min_memory')}
                    </label>
                    <input
                      value={form.min_memory}
                      onChange={(e) => setForm((f) => ({ ...f, min_memory: e.target.value }))}
                      placeholder="1G"
                      className={INPUT_CLS + ' font-mono'}
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                    {t('server_settings.jvm_args')}
                  </label>
                  <input
                    value={form.jvm_args}
                    onChange={(e) => setForm((f) => ({ ...f, jvm_args: e.target.value }))}
                    placeholder={t('server_settings.jvm_placeholder')}
                    className={INPUT_CLS + ' font-mono text-sm'}
                  />
                </div>
                <div>
                  <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1 flex items-center gap-1.5">
                    <Coffee size={16} className="text-pastel-pink" />
                    <span>{t('server_settings.java_version')}</span>
                  </label>
                  <select
                    value={form.java_version}
                    onChange={(e) => setForm((f) => ({ ...f, java_version: e.target.value }))}
                    disabled={!canWriteSettings}
                    className={INPUT_CLS + ' font-medium'}
                  >
                    <option value="">
                      {recommendedMajor
                        ? t('server_settings.java_version_auto', { major: recommendedMajor })
                        : t('server_settings.java_version_auto_plain')}
                    </option>
                    {javaSelectOptions.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                    {isCustomJavaMissing &&
                      !javaSelectOptions.some((opt) => opt.value === form.java_version) && (
                        <option value={form.java_version}>
                          Java {form.java_version} ({t('common.unknown')})
                        </option>
                      )}
                  </select>
                  {isCustomJavaMissing && (
                    <div className="mt-2 p-3 rounded-xl border border-amber-300/60 bg-amber-50 dark:border-amber-700/40 dark:bg-amber-900/20 text-xs text-amber-700 dark:text-amber-300 space-y-1">
                      <div className="flex items-start gap-1.5 font-semibold">
                        <AlertTriangle size={14} className="shrink-0 mt-0.5" />
                        <span>
                          {t('server_settings.java_version_missing_warning', {
                            version: form.java_version,
                          })}
                        </span>
                      </div>
                      <div>
                        <Link
                          href="/admin/java"
                          className="underline hover:text-amber-800 dark:hover:text-amber-200"
                        >
                          {t('server_settings.java_manage_link')} →
                        </Link>
                      </div>
                    </div>
                  )}
                  <p className="text-xs text-gray-400 mt-1">{t('server_settings.java_version_hint')}</p>
                </div>
              </>
            )}
            {/* EN: Live preview of generated startup launch command (read-only).
                JA: 生成された起動コマンドのリアルタイムプレビュー（読取専用）。 */}
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.launch_preview_title')}
              </label>
              <div className="w-full px-4 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border bg-gray-50 dark:bg-dream-bg font-mono text-xs text-gray-700 dark:text-gray-200 break-all select-all">
                {launchPreview || '…'}
              </div>
              {/* EN: Warning banner displayed when startup executable or jar file is missing. / JA: 起動実行可能ファイルまたはJARファイル不在時の警告バナー。 */}
              {!launchFileExists && (
                <p className="text-xs text-red-500 font-semibold mt-1">
                  {t('server_settings.launch_file_missing_warning', {
                    file: (form.launch_file || '').trim(),
                  })}
                </p>
              )}
              <p className="text-xs text-gray-400 mt-1">{t('server_settings.launch_preview_hint')}</p>
            </div>
            <div className="flex items-center gap-3">
              <input
                type="checkbox"
                id="auto-restart"
                checked={form.auto_restart}
                onChange={(e) => setForm((f) => ({ ...f, auto_restart: e.target.checked }))}
                className="w-4 h-4 accent-blue-400"
              />
              <label htmlFor="auto-restart" className="text-sm font-bold text-gray-700 dark:text-white">
                {t('server_settings.auto_restart')}
              </label>
            </div>
          </div>
        </div>

        {/* EN: Server tag manager section. / JA: サーバータグ管理セクション。 */}
        <ServerTagManager serverId={serverId} autoTags={autoTags} />

        {/* EN: RCON configuration section (applicable to Java servers only). / JA: RCON設定セクション（Javaサーバー限定）。 */}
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
                <input
                  type="checkbox"
                  id="rcon-enabled"
                  checked={form.rcon_enabled}
                  onChange={(e) => setForm((f) => ({ ...f, rcon_enabled: e.target.checked }))}
                  className="w-4 h-4 accent-blue-400"
                />
                <label htmlFor="rcon-enabled" className="text-sm font-bold text-gray-700 dark:text-white">
                  {t('servers.settings.rcon_enabled')}
                </label>
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('servers.settings.rcon_port')}
                </label>
                <input
                  type="number"
                  min={1}
                  max={65535}
                  value={form.rcon_port}
                  onChange={(e) => setForm((f) => ({ ...f, rcon_port: e.target.value }))}
                  placeholder="25575"
                  className={INPUT_CLS + ' font-mono'}
                />
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('servers.settings.rcon_password')}
                </label>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-mono text-gray-500 flex-1">
                    {rconPasswordSet ? '••••••••' : '—'}
                  </span>
                  <button
                    type="button"
                    onClick={regenerateRcon}
                    disabled={rconRegenerating}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl btn-puffy text-gray-700 font-bold text-xs disabled:opacity-50"
                  >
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

        {/* EN: Discord webhook integration section. / JA: Discord Webhook連携セクション。 */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Bell size={20} className="text-pastel-pink" /> {t('server_settings.discord_title')}
          </h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.discord_bot_token')}
              </label>
              <input
                type="password"
                value={form.discord_bot_token}
                onChange={(e) => setForm((f) => ({ ...f, discord_bot_token: e.target.value }))}
                placeholder={t('server_settings.discord_bot_placeholder')}
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.discord_channel')}
              </label>
              <input
                value={form.discord_channel_id}
                onChange={(e) => setForm((f) => ({ ...f, discord_channel_id: e.target.value }))}
                placeholder="123456789012345678"
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono"
              />
            </div>
            <div>
              <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                {t('server_settings.discord_webhook')}
              </label>
              <div className="flex gap-2">
                <input
                  value={webhookUrl}
                  onChange={(e) => setWebhookUrl(e.target.value)}
                  placeholder="https://discord.com/api/webhooks/..."
                  className="flex-1 px-4 py-2.5 rounded-2xl border-2 border-pastel-pink/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-pink bg-white font-mono text-sm"
                />
                <button
                  onClick={testWebhook}
                  className="px-4 py-2 btn-puffy btn-puffy-pink text-gray-700 font-bold text-sm rounded-2xl"
                >
                  {t('server_settings.webhook_test')}
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* EN: Server-scoped Discord credentials panel. / JA: サーバー個別Discord資格情報パネル。 */}
        <div className="card-puffy p-6">
          <DiscordCredentialsPanel scope="server" serverId={serverId} />
        </div>

        {/* EN: Dynmap and external map link section. / JA: Dynmapおよび外部マップリンク設定セクション。 */}
        <div className="card-puffy p-6">
          <h2 className="font-black text-gray-800 dark:text-white text-xl mb-4 flex items-center gap-2">
            <Globe size={20} className="text-pastel-blue" /> {t('server_settings.dynmap_title')}
          </h2>
          <div>
            <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
              {t('server_settings.dynmap_url')}
            </label>
            <input
              value={form.dynmap_url}
              onChange={(e) => setForm((f) => ({ ...f, dynmap_url: e.target.value }))}
              placeholder="http://your-server:8123"
              className={INPUT_CLS}
            />
            {form.dynmap_url && (
              <a
                href={form.dynmap_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-blue-400 hover:underline mt-1 inline-block"
              >
                {t('server_settings.dynmap_open')}
              </a>
            )}
          </div>
        </div>

        {/* EN: Server icon preview, upload button, and delete control section.
            JA: サーバーアイコンのプレビュー、ファイル選択ボタン、および削除制御セクション。 */}
        <div className="card-puffy p-6 space-y-4">
          <div className="flex items-center gap-2">
            <ImageIcon size={20} className="text-pastel-blue" />
            <h2 className="font-black text-gray-800 dark:text-white text-xl">
              {t('server_settings.icon_title')}
            </h2>
          </div>

          <input
            ref={iconInputRef}
            id="server-icon-upload"
            type="file"
            accept="image/png"
            disabled={!canWriteSettings || iconBusy}
            onChange={handleIconFileChange}
            className="sr-only"
          />

          <div className="flex flex-col sm:flex-row sm:items-center gap-4 p-4 rounded-2xl border-2 border-pastel-blue/30 dark:border-dream-border bg-pastel-blue/5 dark:bg-dream-surface/50">
            <label
              htmlFor="server-icon-upload"
              title={t('server_settings.icon_select_file')}
              className={`group relative rounded-2xl p-1 border-2 border-dashed border-pastel-blue/50 dark:border-dream-border hover:border-pastel-blue transition-colors ${
                canWriteSettings && !iconBusy ? 'cursor-pointer' : 'cursor-not-allowed opacity-60'
              }`}
            >
              <ServerIcon
                server={{
                  id: server.id,
                  server_type: (form.server_type || server.server_type) as any,
                  has_custom_icon: hasCustomIcon,
                }}
                size={64}
                refreshKey={iconRefreshKey}
                className="rounded-xl"
              />
            </label>

            <div className="flex-1 space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold ${
                    hasCustomIcon
                      ? 'bg-pastel-green/40 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300'
                      : 'bg-gray-100 text-gray-600 dark:bg-dream-border dark:text-gray-300'
                  }`}
                >
                  {hasCustomIcon
                    ? t('server_settings.icon_status_custom')
                    : t('server_settings.icon_status_default')}
                </span>
                {selectedIconName && (
                  <span className="text-xs font-mono text-gray-500 dark:text-gray-400 truncate max-w-[220px]">
                    {selectedIconName}
                  </span>
                )}
              </div>
              <p className="text-xs font-semibold text-gray-500 dark:text-gray-400">
                {t('server_settings.icon_hint')}
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <label
                  htmlFor="server-icon-upload"
                  className={`btn-puffy px-4 py-2 rounded-2xl text-xs font-bold text-gray-700 dark:text-gray-100 inline-flex items-center gap-2 cursor-pointer ${
                    !canWriteSettings || iconBusy
                      ? 'opacity-50 cursor-not-allowed pointer-events-none'
                      : ''
                  }`}
                >
                  <Upload size={14} className="text-pastel-blue" />
                  <span>{t('server_settings.icon_select_file')}</span>
                </label>

                <button
                  type="button"
                  disabled={!hasCustomIcon || !canWriteSettings || iconBusy}
                  onClick={handleIconDelete}
                  className="btn-puffy px-4 py-2 rounded-2xl text-xs font-bold text-red-500 hover:text-red-600 dark:text-red-400 inline-flex items-center gap-1.5 disabled:opacity-50 disabled:cursor-not-allowed disabled:pointer-events-none"
                >
                  <Trash2 size={14} />
                  <span>{t('server_settings.icon_delete')}</span>
                </button>
              </div>
            </div>
          </div>
        </div>

        <div className="card-puffy p-6 space-y-3">
          <label className="font-bold text-gray-800 dark:text-white">
            {t('server_settings.metrics_retention_days')}
          </label>
          <input
            type="number"
            min="0"
            max="36500"
            value={form.metrics_retention_days}
            onChange={(e) => setForm({ ...form, metrics_retention_days: e.target.value })}
            className={INPUT_CLS}
          />
          <p className="text-xs text-gray-500 dark:text-gray-400">
            {t('server_settings.metrics_retention_hint')}
          </p>
        </div>

        {/* EN: Settings save button section. / JA: 設定保存ボタンセクション。 */}
        {/* EN: Save button rendered when user has server settings write permission. / JA: サーバー設定変更権限保持時のみ保存ボタンを表示。 */}
        {canWriteSettings && (
          <button
            onClick={save}
            disabled={saving}
            className="btn-puffy w-full py-4 text-gray-700 font-black text-lg flex items-center justify-center gap-2 disabled:opacity-50"
          >
            <Save size={20} />
            {saving ? t('server_settings.saving') : t('server_settings.save_btn')}
          </button>
        )}

        {/* EN: Danger zone section for server deletion. / JA: サーバー削除用の危険ゾーンセクション。 */}
        <div className="card-puffy p-6 border-2 border-red-200 dark:border-red-900">
          <h2 className="font-black text-red-500 text-xl mb-4 flex items-center gap-2">
            <Trash2 size={20} /> {t('server_settings.danger_title')}
          </h2>
          {!showDelete ? (
            <button
              onClick={() => setShowDelete(true)}
              className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl"
            >
              {t('server_settings.danger_delete_btn')}
            </button>
          ) : (
            <div className="space-y-4">
              <p className="text-sm text-red-500 font-semibold">{t('server_settings.danger_warning')}</p>
              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="delete-files"
                  checked={deleteFiles}
                  onChange={(e) => setDeleteFiles(e.target.checked)}
                  className="w-4 h-4 accent-red-400"
                />
                <label htmlFor="delete-files" className="text-sm font-bold text-red-500">
                  {t('server_settings.danger_delete_files')}
                </label>
              </div>
              <div>
                <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">
                  {t('server_settings.danger_confirm_label', { name: server.name })}
                </label>
                <input
                  value={deleteConfirm}
                  onChange={(e) => setDeleteConfirm(e.target.value)}
                  placeholder={server.name}
                  className="w-full px-4 py-2.5 rounded-2xl border-2 border-red-300 dark:border-red-800 dark:bg-dream-surface dark:text-white focus:outline-none focus:border-red-500 bg-white"
                />
              </div>
              <div className="flex gap-3">
                <button
                  onClick={handleDelete}
                  disabled={deleteConfirm !== server.name}
                  className="btn-puffy btn-puffy-danger px-6 py-3 text-white font-bold rounded-2xl disabled:opacity-50"
                >
                  {t('server_settings.danger_execute')}
                </button>
                <button
                  onClick={() => {
                    setShowDelete(false)
                    setDeleteConfirm('')
                  }}
                  className="px-6 py-3 rounded-2xl border-2 border-gray-300 dark:border-dream-border text-gray-600 dark:text-gray-300 font-bold hover:bg-gray-50 dark:hover:bg-dream-surface"
                >
                  {t('server_settings.danger_cancel')}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  )
}
