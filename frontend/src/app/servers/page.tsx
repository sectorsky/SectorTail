'use client'
import { useEffect, useState, useCallback, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import ServerCard from '@/components/server/ServerCard'
// [今回追加] サーバー作成権限 (server.create) に基づくボタン表示制御。
import { useAuth } from '@/contexts/AuthContext'
import { PERM } from '@/lib/permissions'
import { serverApi } from '@/lib/api'
import api from '@/lib/api'
import { MinecraftServer } from '@/types'
import { Plus, RefreshCw, X, Trash2, AlertTriangle, HardDriveDownload, FolderOpen, FolderUp, Upload } from 'lucide-react'
// [TSK-01] MC バージョン選択の共通コンポーネント (CreateModal / ImportModal 共有)。
import McVersionSelector from '@/components/server/McVersionSelector'
// [TSK-02] 孤児サーバーのサイズ表示 (formatBytes) に使用。
import { formatBytes } from '@/lib/utils'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'
import { extractErrorMessage } from '@/lib/utils'
// [TSK-04] タスク起動直後に通知ストアへ即時リフレッシュを要求し、
// ヘッダーの通知バッジ反映遅延 (最大 5s) を解消する。
import { refreshNotificationsNow } from '@/lib/notificationStore'

const SERVER_TYPES = ['vanilla', 'paper', 'forge', 'neoforge', 'fabric', 'bedrock'] as const
const INPUT_CLS = 'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm'

// NeoForge バージョンメタデータのシェイプ
// /servers/neoforge-versions が返すレスポンスと一致する。
type NeoForgeVersionItem = { version: string; stable: boolean }
type NeoForgeMeta = {
  mc_versions: string[]
  by_mc_version: Record<string, NeoForgeVersionItem[]>
  latest_stable: string | null
}

// ────────────────────────────── DeleteModal ──────────────────────────────────
function DeleteModal({ server, onClose, onDeleted }: {
  server: MinecraftServer; onClose: () => void; onDeleted: () => void
}) {
  const { t } = useI18n()
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [loading, setLoading] = useState(false)

  const handleDelete = async () => {
    setLoading(true)
    try {
      await serverApi.delete(server.id, deleteFiles)
      // [i18n] 日本語鍵括弧のハードコードを廃止し、{name} パラメタ付きキーに統一。
      toast.success(t('servers.delete_success', { name: server.display_name || server.name }))
      onDeleted(); onClose()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('servers.delete_error'), t))
    } finally { setLoading(false) }
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-md p-8 relative">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <div className="flex items-center gap-3 mb-4">
          <div className="w-12 h-12 bg-red-100 rounded-2xl flex items-center justify-center">
            <AlertTriangle size={24} className="text-red-500" />
          </div>
          <div>
            <h2 className="text-xl font-black text-gray-800 dark:text-white">{t('servers.delete_modal_title')}</h2>
            <p className="text-sm text-gray-400">{server.display_name || server.name}</p>
          </div>
        </div>
        <p className="text-sm text-gray-600 dark:text-gray-300 mb-4">{t('servers.delete_confirm')}</p>
        <label className="flex items-start gap-3 p-3 rounded-xl border-2 border-red-200 dark:border-red-900/40 bg-red-50 dark:bg-red-900/10 cursor-pointer mb-6">
          <input type="checkbox" checked={deleteFiles} onChange={e => setDeleteFiles(e.target.checked)} className="mt-0.5 w-4 h-4 rounded accent-red-500" />
          <div>
            <p className="text-sm font-bold text-red-600">{t('servers.delete_files')}</p>
            <p className="text-xs text-red-400 mt-0.5">{t('servers.delete_files_desc')}</p>
          </div>
        </label>
        <div className="flex gap-3">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border font-bold text-gray-500 hover:bg-gray-50 dark:hover:bg-dream-surface transition-colors">
            {t('common.cancel')}
          </button>
          <motion.button whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }} onClick={handleDelete} disabled={loading}
            className="flex-1 py-2.5 rounded-2xl bg-red-500 text-white font-bold shadow-btn disabled:opacity-50 flex items-center justify-center gap-2">
            <Trash2 size={15} /> {loading ? t('common.deleting') : t('servers.delete_btn')}
          </motion.button>
        </div>
      </motion.div>
    </motion.div>
  )
}

// ────────────────────────────── CreateModal ──────────────────────────────────
function CreateModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const { t } = useI18n()
  const [form, setForm] = useState(() => ({
    name: '', display_name: '', server_type: 'vanilla',
    mc_version: '', max_memory: '2G', min_memory: '1G',
    // [改修④] サブポート (Bedrock=server-portv6 / Java=query.port)。
    // 空欄は「自動 (Bedrock=port+1 / Java=port と同値)」。
    // [i18n] 既定 MOTD の英語ハードコードを廃止し、言語ごとの辞書から取得する。
    port: '', port_secondary: '', motd: t('servers.default_motd'),
    auto_restart: false,
  }))
  const [loading, setLoading]                 = useState(false)
  const [mcVersions, setMcVersions]           = useState<string[]>([])
  const [versionsLoading, setVersionsLoading] = useState(true)
  const [systemInfo, setSystemInfo] = useState<{ os?: string; is_termux?: boolean } | null>(null)

  // Forge
  const [forgeVersions, setForgeVersions] = useState<{ latest: string | null; recommended: string | null; versions: string[] }>({ latest: null, recommended: null, versions: [] })
  const [forgeVersion, setForgeVersion]   = useState('')
  const [forgeLoading, setForgeLoading]   = useState(false)

  // Paper — バージョン選択 + ビルド選択
  const [paperVersions, setPaperVersions] = useState<string[]>([])
  const [paperVersionsLoading, setPaperVersionsLoading] = useState(false)
  const [paperBuilds, setPaperBuilds] = useState<{ build: number; channel: string; promoted: boolean }[]>([])
  const [paperBuild, setPaperBuild]   = useState('')
  const [paperLoading, setPaperLoading] = useState(false)

  // NeoForge — MC バージョン -> NeoForge バージョンのドリルダウン選択
  // backend (/servers/neoforge-versions) から一括取得したものを、MC バージョンごとに絞り込む。
  const [neoforgeMeta, setNeoforgeMeta] = useState<NeoForgeMeta>({
    mc_versions: [], by_mc_version: {}, latest_stable: null,
  })
  const [neoforgeMcVersion, setNeoforgeMcVersion] = useState('')
  const [neoforgeVersion,   setNeoforgeVersion]   = useState('')
  const [neoforgeLoading,   setNeoforgeLoading]   = useState(false)
  const [showNeoforgeUnstable, setShowNeoforgeUnstable] = useState(false)

  // Fabric — 3-tier version selection
  const [fabricLoaders,    setFabricLoaders]    = useState<{ version: string; stable: boolean }[]>([])
  const [fabricInstallers, setFabricInstallers] = useState<{ version: string; stable: boolean }[]>([])
  const [fabricLoaderVer,    setFabricLoaderVer]    = useState('')
  // Vanilla: スナップショット表示トグル
  const [showSnapshot, setShowSnapshot] = useState(false)
  const [allMcVersions, setAllMcVersions] = useState<{id: string; type: string}[]>([])
  // Fabric: 不安定版表示トグル
  const [showFabricUnstable, setShowFabricUnstable] = useState(false)
  const [fabricInstallerVer, setFabricInstallerVer] = useState('')
  const [fabricLoading, setFabricLoading] = useState(false)

  // Bedrock — manual URL fallback + auto-transition on fetch failure
  const [bedrockManualUrl, setBedrockManualUrl] = useState('')
  const [showBedrockManual, setShowBedrockManual] = useState(false)
  // 自動取得が失敗した際に true になり、手動入力を強調表示する
  const [bedrockFetchFailed, setBedrockFetchFailed] = useState(false)

  const isTermux = systemInfo?.is_termux === true || systemInfo?.os === 'termux'
  const isBedrock  = form.server_type === 'bedrock'
  const isForge    = form.server_type === 'forge'
  const isNeoForge = form.server_type === 'neoforge'
  const isPaper    = form.server_type === 'paper'
  const isFabric   = form.server_type === 'fabric'

  useEffect(() => {
    let cancelled = false
    serverApi.systemInfo().then(response => {
      if (!cancelled) setSystemInfo(response.data)
    }).catch(() => {
      // System information is an optional enhancement; keep all choices available on failure.
      if (!cancelled) setSystemInfo(null)
    })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    if (isTermux && form.server_type === 'bedrock') {
      setForm(current => ({ ...current, server_type: 'vanilla' }))
      toast.error(t('servers.bedrock_not_on_termux'))
    }
  }, [isTermux, form.server_type, t])

  // MC バージョン一覧（Mojang version_manifest_v2 から全バージョン取得）
  useEffect(() => {
    serverApi.getMcVersions()
      .then(res => {
        const { versions, latest_release } = res.data
        // 全バージョン保持（snapshot含む）
        setAllMcVersions(versions || [])
        // 初期は release のみ
        const releases = (versions || []).filter((v: any) => v.type === 'release').map((v: any) => v.id)
        setMcVersions(releases.length > 0 ? releases : ['1.21.11', '1.21.4', '1.21.1', '1.20.4'])
        setForm(f => ({ ...f, mc_version: latest_release || releases[0] || '1.21.11' }))
      })
      .catch(() => {
        const fallback = ['1.21.11', '1.21.4', '1.21.1', '1.20.4', '1.20.1', '1.19.4', '1.18.2']
        setAllMcVersions(fallback.map(id => ({ id, type: 'release' })))
        setMcVersions(fallback)
        setForm(f => ({ ...f, mc_version: fallback[0] }))
      })
      .finally(() => setVersionsLoading(false))
  }, [])

  // snapshot トグル時にバージョンリストを更新
  useEffect(() => {
    if (allMcVersions.length === 0) return
    const filtered = showSnapshot
      ? allMcVersions.map((v: any) => v.id)
      : allMcVersions.filter((v: any) => v.type === 'release').map((v: any) => v.id)
    setMcVersions(filtered)
    if (!filtered.includes(form.mc_version)) {
      setForm(f => ({ ...f, mc_version: filtered[0] || '' }))
    }
  }, [showSnapshot, allMcVersions])

  // Paper バージョン一覧（一度だけ取得）
  useEffect(() => {
    if (!isPaper) return
    if (paperVersions.length > 0) return  // 取得済みなら再取得しない
    setPaperVersionsLoading(true)
    api.get('/servers/paper-versions')
      .then(res => {
        const versions = res.data.stable_versions || res.data.versions || []
        setPaperVersions(versions)
        // MC バージョンを最新の Paper 対応版に初期化
        if (versions.length > 0) {
          const isInPaper = versions.includes(form.mc_version)
          if (!isInPaper) {
            setForm(f => ({ ...f, mc_version: versions[0] }))
          }
        }
      })
      .catch(() => setPaperVersions([]))
      .finally(() => setPaperVersionsLoading(false))
  }, [isPaper])

  // Forge バージョン一覧 (maven-metadata.xml 由来のビルド番号)
  useEffect(() => {
    if (!isForge || !form.mc_version) return
    setForgeLoading(true)
    api.get(`/servers/forge-versions?mc_version=${form.mc_version}`)
      .then(res => {
        setForgeVersions(res.data)
        setForgeVersion(res.data.latest || res.data.versions[0] || '')
      })
      .catch(() => setForgeVersions({ latest: null, recommended: null, versions: [] }))
      .finally(() => setForgeLoading(false))
  }, [isForge, form.mc_version])

  // NeoForge バージョン一覧 (NeoForged Maven の maven-metadata.xml 由来)
  // バックエンドが MC バージョンごとにグルーピング済みで返すため、
  // ドリルダウンを 1 回の API コールで構築できる。
  useEffect(() => {
    if (!isNeoForge) return
    if (neoforgeMeta.mc_versions.length > 0) return  // 取得済みなら再取得しない
    setNeoforgeLoading(true)
    serverApi.getNeoForgeVersions()
      .then(res => {
        const data = res.data as NeoForgeMeta
        setNeoforgeMeta(data)
        // 初期選択: latest_stable が含まれる MC バージョンを選ぶ。
        let initMc = ''
        if (data.latest_stable) {
          for (const mc of data.mc_versions) {
            if ((data.by_mc_version[mc] || []).some(v => v.version === data.latest_stable)) {
              initMc = mc
              break
            }
          }
        }
        if (!initMc && data.mc_versions.length > 0) initMc = data.mc_versions[0]
        setNeoforgeMcVersion(initMc)
        const list = (data.by_mc_version[initMc] || [])
        const firstStable = list.find(v => v.stable) || list[0]
        setNeoforgeVersion(firstStable ? firstStable.version : '')
      })
      .catch(() => {
        setNeoforgeMeta({ mc_versions: [], by_mc_version: {}, latest_stable: null })
      })
      .finally(() => setNeoforgeLoading(false))
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isNeoForge])

  // NeoForge: MC バージョン変更時は NeoForge バージョンを reset
  useEffect(() => {
    if (!isNeoForge) return
    const list = neoforgeMeta.by_mc_version[neoforgeMcVersion] || []
    const visible = list.filter(v => showNeoforgeUnstable || v.stable)
    if (visible.length === 0) {
      setNeoforgeVersion('')
      return
    }
    if (!visible.some(v => v.version === neoforgeVersion)) {
      setNeoforgeVersion(visible[0].version)
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [neoforgeMcVersion, showNeoforgeUnstable, neoforgeMeta])

  // Paper ビルド一覧（バージョン変更時 + バージョン一覧取得完了時に再取得）
  useEffect(() => {
    if (!isPaper || !form.mc_version) return
    setPaperLoading(true)
    setPaperBuilds([])
    api.get(`/servers/paper-builds?mc_version=${form.mc_version}`)
      .then(res => {
        const builds = res.data.builds || []
        setPaperBuilds(builds)
        if (res.data.latest) setPaperBuild(String(res.data.latest))
        else if (builds.length > 0) setPaperBuild(String(builds[0].build))
      })
      .catch(() => setPaperBuilds([]))
      .finally(() => setPaperLoading(false))
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isPaper, form.mc_version, paperVersions.length])

  // Fabric バージョン一覧（MC バージョン変更時に再取得）
  useEffect(() => {
    if (!isFabric || !form.mc_version) return
    setFabricLoading(true)
    setFabricLoaders([])
    setFabricInstallers([])
    setFabricLoaderVer('')
    setFabricInstallerVer('')
    api.get(`/servers/fabric-versions?mc_version=${form.mc_version}`)
      .then(res => {
        const { loaders, installers } = res.data
        setFabricLoaders(loaders || [])
        setFabricInstallers(installers || [])
        // デフォルト: stable な最新を選択
        const stableLoader = (loaders || []).find((l: any) => l.stable) || loaders?.[0]
        const stableInstaller = (installers || []).find((i: any) => i.stable) || installers?.[0]
        if (stableLoader)    setFabricLoaderVer(stableLoader.version)
        if (stableInstaller) setFabricInstallerVer(stableInstaller.version)
      })
      .catch(() => {
        setFabricLoaders([])
        setFabricInstallers([])
      })
      .finally(() => setFabricLoading(false))
  }, [isFabric, form.mc_version])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      if (isTermux && isBedrock) {
        toast.error(t('servers.bedrock_not_on_termux'))
        return
      }
      // [改修④] サブポートも個別に送信する (空欄は undefined = 自動)。
      const payload: any = {
        ...form,
        port: form.port ? Number(form.port) : undefined,
        port_secondary: form.port_secondary ? Number(form.port_secondary) : undefined,
      }
      if (isForge && forgeVersion) {
        payload.forge_version = forgeVersion
        payload.jar_file = `forge-${form.mc_version}-${forgeVersion}-installer.jar`
      }
      if (isNeoForge) {
        if (!neoforgeVersion) {
          toast.error(t('servers.neoforge_version_required'))
          setLoading(false)
          return
        }
        // NeoForge は mc_version を NeoForge version から導出した値で上書きして送る。
        // これにより backend の get_required_java が正しい Java を選べる。
        payload.mc_version = neoforgeMcVersion || form.mc_version
        payload.neoforge_version = neoforgeVersion
        payload.jar_file = `neoforge-${neoforgeVersion}-installer.jar`
      }
      if (isPaper && paperBuild) {
        payload.paper_build = Number(paperBuild)
        payload.jar_file = `paper-${form.mc_version}-${paperBuild}.jar`
      }
      if (isFabric) {
        payload.fabric_loader_version    = fabricLoaderVer
        payload.fabric_installer_version = fabricInstallerVer
        payload.jar_file = 'fabric-server.jar'
      }
      if (isBedrock && bedrockManualUrl.trim()) {
        payload.bedrock_manual_url = bedrockManualUrl.trim()
      }
      // [TSK-02] Bedrock には jar 概念が存在しないため、jar_file / launch_file は
      // 空送信としバックエンドの正規化 (jar_file="" / launch_file=bedrock_server[.exe])
      // に委譲する。schemas.ServerCreate.jar_file の既定値 "server.jar" の流入を防ぐ。
      if (isBedrock) {
        payload.jar_file = ''
        payload.launch_file = ''
      }
      await serverApi.create(payload)
      toast.success(t('servers.create_success'))
      // タスクが即座に表示されるようカスタムイベントを発火
      window.dispatchEvent(new CustomEvent('task-started'))
      // [TSK-04] 作成タスク開始を通知ストアへ即時反映 (ポーリング再スケジュール)
      refreshNotificationsNow()
      onCreated(); onClose()
    } catch (e: any) {
      const detail = extractErrorMessage(e, t('common.error'), t)
      toast.error(detail)
      // Bedrock の場合、バージョン取得失敗エラーを検知して手動入力へ自動遷移
      if (isBedrock && !bedrockManualUrl.trim()) {
        const isVersionFetchErr =
          detail.toLowerCase().includes('bedrock') ||
          detail.toLowerCase().includes('could not') ||
          detail.toLowerCase().includes('version')
        if (isVersionFetchErr) {
          setBedrockFetchFailed(true)
          setShowBedrockManual(true)
        }
      }
    } finally { setLoading(false) }
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] overflow-y-auto">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-6">{t('servers.create_modal_title')}</h2>
        <form onSubmit={submit} className="space-y-4">
          {/* サーバー名 / 表示名 */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.server_name')} *</label>
              <input required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder={t('servers.server_name_placeholder')} className={INPUT_CLS} />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.display_name')}</label>
              <input value={form.display_name} onChange={e => setForm({ ...form, display_name: e.target.value })} placeholder={t('servers.display_name_placeholder')} className={INPUT_CLS} />
            </div>
          </div>

          {isTermux && <div className="flex items-start gap-2 rounded-2xl border border-amber-300/60 bg-amber-50 px-3 py-3 text-xs font-semibold text-amber-700 dark:border-amber-700/40 dark:bg-amber-900/20 dark:text-amber-300"><span>!</span><span>{t('servers.bedrock_not_on_termux_hint')}</span></div>}

          {/* 種別 / MCバージョン */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.server_type')}</label>
              <select 
                value={form.server_type} 
                onChange={e => {
                  const newType = e.target.value;
                  if (newType === 'bedrock' && isTermux) {
                    toast.error(t('servers.bedrock_not_on_termux'))
                    return
                  }
                  let newVersion = form.mc_version;
                  // [Fix③] エディション切替時にバージョンを適切なデフォルトにリセット
                  if (newType === 'paper' && paperVersions.length > 0) {
                    newVersion = paperVersions[0];
                  } else if (newType === 'neoforge') {
                    // NeoForge は mc_version を NeoForge メタデータから導出するので
                    // ここで値を上書きしない (送信時に submit() 側で上書き)
                  } else if (newType !== 'paper' && mcVersions.length > 0) {
                    newVersion = mcVersions[0];
                  }
                  setForm(f => ({ ...f, server_type: newType, mc_version: newVersion }));
                }} 
                className={INPUT_CLS}
              >
                {/* [改修②-種別名] セレクトボックスの選択肢も生の server_type
                    ("vanilla" 等) ではなく、詳細画面と同じ i18n キー
                    server.type.* (ja: バニラ / en: Vanilla) で表示する。
                    これにより画面間での種別名の揺れを完全に解消する。 */}
                {SERVER_TYPES.map(t2 => <option key={t2} value={t2} disabled={t2 === 'bedrock' && isTermux}>{t(`server.type.${t2}`) || t2}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                <span className="flex items-center justify-between gap-2">
                  <span>
                    {t('servers.mc_version')} {versionsLoading && <span className="text-gray-300 ml-1">{t('servers.version_loading')}</span>}
                    {isBedrock && <span className="text-blue-400 ml-1">{t('servers.bedrock_auto')}</span>}
                  </span>
                  {!isBedrock && !isForge && !isNeoForge && !isPaper && (
                    <label className="flex items-center gap-1 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={showSnapshot}
                        onChange={e => setShowSnapshot(e.target.checked)}
                        className="w-3 h-3 rounded accent-pastel-pink"
                      />
                      <span className="text-[10px] text-gray-400 font-normal">{t('servers.show_snapshot')}</span>
                    </label>
                  )}
                </span>
              </label>
              {isBedrock ? (
                <div className="h-10 px-3 rounded-2xl border-2 border-pastel-blue/30 bg-pastel-blue/10 dark:bg-dream-surface/60 dark:border-dream-border flex items-center justify-between gap-2 shadow-[inset_0_2px_6px_rgba(189,224,254,0.15)] overflow-hidden">
                  <div className="flex items-center gap-1.5 min-w-0 flex-1 overflow-hidden">
                    <span className="text-sm flex-shrink-0">📦</span>
                    <span className="text-gray-500 dark:text-gray-400 text-xs font-semibold truncate">{t('servers.bedrock_auto_download')}</span>
                    {bedrockFetchFailed && (
                      <span className="text-[10px] font-bold text-red-400 flex-shrink-0">⚠️</span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => { setShowBedrockManual(v => !v); setBedrockFetchFailed(false) }}
                    className={[
                      'flex items-center gap-1 text-[11px] font-black px-2.5 py-1 rounded-xl flex-shrink-0 transition-all',
                      showBedrockManual
                        ? 'bg-gray-100 dark:bg-dream-bg text-gray-600 dark:text-gray-300 shadow-[inset_0_1px_3px_rgba(0,0,0,0.1)]'
                        : bedrockFetchFailed
                          ? 'bg-gradient-to-r from-red-400/80 to-pastel-pink text-white shadow-btn animate-pulse'
                          : 'bg-gradient-to-r from-pastel-pink/90 to-pastel-blue/90 dark:from-dream-neon-pink dark:to-dream-neon-blue text-gray-800 shadow-btn hover:shadow-puffy-pink active:translate-y-px',
                    ].join(' ')}
                  >
                    <span>{showBedrockManual ? '✕' : '🔗'}</span>
                    <span>{showBedrockManual ? t('servers.bedrock_hide_manual') : bedrockFetchFailed ? t('servers.bedrock_fetch_failed_short') : t('servers.bedrock_use_manual')}</span>
                  </button>
                </div>
              ) : isPaper ? (
                paperVersions.length > 0 ? (
                  <select value={form.mc_version} onChange={e => setForm({ ...form, mc_version: e.target.value })} className={INPUT_CLS}>
                    {paperVersions.map(v => <option key={v} value={v}>{v}</option>)}
                  </select>
                ) : (
                  <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                    {paperVersionsLoading ? t('servers.version_loading') : t('servers.paper_hint')}
                  </div>
                )
              ) : isNeoForge ? (
                // NeoForge: MC バージョンは NeoForge メタデータから選ぶためドリルダウンの一段目をここに表示
                neoforgeMeta.mc_versions.length > 0 ? (
                  <select
                    value={neoforgeMcVersion}
                    onChange={e => setNeoforgeMcVersion(e.target.value)}
                    className={INPUT_CLS}
                  >
                    {neoforgeMeta.mc_versions.map(v => (
                      <option key={v} value={v}>{v}</option>
                    ))}
                  </select>
                ) : (
                  <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                    {neoforgeLoading ? t('servers.version_loading') : t('servers.neoforge_hint')}
                  </div>
                )
              ) : mcVersions.length > 0 ? (
                <select value={form.mc_version} onChange={e => setForm({ ...form, mc_version: e.target.value })} className={INPUT_CLS}>
                  {mcVersions.map(v => <option key={v} value={v}>{v}</option>)}
                </select>
              ) : (
                <input value={form.mc_version} onChange={e => setForm({ ...form, mc_version: e.target.value })} placeholder="1.21.11" className={INPUT_CLS} />
              )}
            </div>
          </div>

          {/* ─── Bedrock 手動 URL 入力 — ぷっくりクレイモーフデザイン ─── */}
          {isBedrock && showBedrockManual && (
            <div className="
              relative overflow-hidden rounded-3xl p-5 space-y-4
              border-2 border-pastel-pink/40 dark:border-dream-neon-pink/30
              bg-gradient-to-br from-white/90 via-pastel-pink/10 to-pastel-blue/10
              dark:from-dream-bg dark:via-dream-surface dark:to-dream-bg
              shadow-[0_8px_32px_rgba(255,200,221,0.25),0_2px_8px_rgba(0,0,0,0.08)]
              dark:shadow-[0_8px_32px_rgba(255,150,200,0.12),0_2px_8px_rgba(0,0,0,0.5)]
            ">
              {/* 自動取得失敗バナー */}
              {bedrockFetchFailed && (
                <div className="flex items-start gap-2 px-3 py-2.5 rounded-2xl bg-red-50 dark:bg-red-900/20 border border-red-200/60 dark:border-red-700/40">
                  <span className="text-sm flex-shrink-0">⚠️</span>
                  <div>
                    <p className="text-xs font-black text-red-600 dark:text-red-400 leading-tight">{t('servers.bedrock_fetch_failed')}</p>
                    <p className="text-[10px] text-red-400 dark:text-red-500 mt-0.5">{t('servers.bedrock_fetch_retry')}</p>
                  </div>
                </div>
              )}
              {/* 装飾: 右上コーナーのグロー */}
              <div className="
                absolute -top-8 -right-8 w-32 h-32 rounded-full opacity-20
                bg-gradient-to-br from-pastel-pink to-pastel-blue
                dark:from-dream-neon-pink dark:to-dream-neon-blue
                pointer-events-none blur-2xl
              " />

              {/* タイトル行 */}
              <div className="flex items-center gap-3">
                <div className="
                  w-9 h-9 rounded-2xl flex-shrink-0 flex items-center justify-center
                  bg-gradient-to-br from-pastel-pink to-pastel-blue
                  dark:from-dream-neon-pink dark:to-dream-neon-blue
                  shadow-[0_4px_12px_rgba(255,200,221,0.5)]
                  dark:shadow-[0_4px_12px_rgba(255,150,200,0.3)]
                ">
                  <span className="text-base">🔗</span>
                </div>
                <div>
                  <p className="font-black text-sm text-gray-800 dark:text-white leading-none mb-0.5">
                    {t('servers.bedrock_manual_title')}
                  </p>
                  <p className="text-xs text-gray-400 dark:text-gray-500">
                    {t('servers.bedrock_manual_hint')}
                  </p>
                </div>
              </div>

              {/* URL 入力フィールド — ぷっくり */}
              <div className="relative">
                <input
                  type="url"
                  value={bedrockManualUrl}
                  onChange={e => setBedrockManualUrl(e.target.value)}
                  placeholder={t('servers.bedrock_manual_placeholder')}
                  className="
                    w-full px-4 py-3 pr-10
                    rounded-2xl border-2 font-mono text-xs font-semibold
                    border-pastel-pink/50 dark:border-dream-neon-pink/30
                    bg-white/95 dark:bg-dream-bg
                    text-gray-700 dark:text-gray-100
                    placeholder-gray-400 dark:placeholder-gray-600
                    focus:outline-none focus:border-pastel-pink dark:focus:border-dream-neon-pink
                    shadow-[inset_0_2px_8px_rgba(255,200,221,0.15)]
                    dark:shadow-[inset_0_2px_8px_rgba(0,0,0,0.3)]
                    transition-all
                  "
                />
                {bedrockManualUrl.trim() && (
                  <span className="
                    absolute right-3 top-1/2 -translate-y-1/2
                    w-5 h-5 rounded-full flex items-center justify-center flex-shrink-0
                    bg-green-400 dark:bg-green-500
                    text-white text-xs font-black
                    shadow-[0_2px_6px_rgba(74,222,128,0.4)]
                  ">✓</span>
                )}
              </div>

              {/* 例テキスト */}
              <p className="text-[10px] text-gray-400 dark:text-gray-600 font-mono px-1 leading-relaxed">
                {t('servers.bedrock_manual_example')}
              </p>

              {/* 設定済みバッジ */}
              {bedrockManualUrl.trim() && (
                <div className="
                  flex items-center gap-2 px-3 py-2 rounded-2xl
                  bg-green-50 dark:bg-green-900/20
                  border border-green-200/80 dark:border-green-700/40
                  shadow-[0_2px_8px_rgba(74,222,128,0.1)]
                ">
                  <span className="w-2 h-2 rounded-full bg-green-400 flex-shrink-0 shadow-[0_0_6px_rgba(74,222,128,0.6)]" />
                  <span className="text-xs font-bold text-green-600 dark:text-green-400">
                    {t('servers.bedrock_manual_ready')}
                  </span>
                </div>
              )}

              {/* 公式サイトリンク */}
              <div className="flex items-center justify-between pt-1">
                <a
                  href="https://www.minecraft.net/download/server/bedrock"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="
                    inline-flex items-center gap-1.5
                    text-xs font-bold
                    text-pastel-pink dark:text-dream-neon-pink
                    hover:text-pink-500 dark:hover:text-pink-300
                    transition-colors underline-offset-2 hover:underline
                  "
                >
                  <span>🌐</span>
                  <span>{t('servers.bedrock_official_link')}</span>
                </a>
                <span className="text-[10px] text-gray-300 dark:text-gray-600">
                  minecraft.net
                </span>
              </div>
            </div>
          )}

          {/* NeoForge バージョン (ドリルダウン 2 段目) */}
          {isNeoForge && (
            <div className="space-y-3 p-3 rounded-2xl bg-orange-50/40 dark:bg-orange-900/10 border-2 border-orange-300/40 dark:border-orange-700/30">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-black text-orange-500 uppercase tracking-wide">NeoForge</span>
                <label className="flex items-center gap-1 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={showNeoforgeUnstable}
                    onChange={e => setShowNeoforgeUnstable(e.target.checked)}
                    className="w-3 h-3 rounded accent-pastel-pink"
                  />
                  <span className="text-[10px] text-gray-400 font-normal">{t('servers.show_unstable')}</span>
                </label>
              </div>
              <div>
                <label className="text-xs font-bold text-gray-500 mb-1 block">
                  {t('servers.neoforge_version')} {neoforgeLoading && <span className="text-gray-300 ml-1">{t('servers.version_loading')}</span>}
                </label>
                {(() => {
                  const list = neoforgeMeta.by_mc_version[neoforgeMcVersion] || []
                  const visible = list.filter(v => showNeoforgeUnstable || v.stable)
                  if (visible.length === 0) {
                    return (
                      <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                        {neoforgeLoading ? t('servers.version_loading') : t('servers.neoforge_hint')}
                      </div>
                    )
                  }
                  return (
                    <select
                      value={neoforgeVersion}
                      onChange={e => setNeoforgeVersion(e.target.value)}
                      className={INPUT_CLS}
                    >
                      {visible.map(v => (
                        <option key={v.version} value={v.version}>
                          {/* [改修-i18n] ハードコードされていた英語ラベル
                              ' (prerelease)' を i18n キー化 (ja: プレリリース)。 */}
                          {v.version}{v.stable ? '' : ` (${t('servers.prerelease_label')})`}{v.version === neoforgeMeta.latest_stable ? ` ⭐${t('servers.forge_latest')}` : ''}
                        </option>
                      ))}
                    </select>
                  )
                })()}
              </div>
              {/* URL プレビュー */}
              {neoforgeVersion && (
                <div className="text-xs font-mono text-gray-400 bg-gray-100 dark:bg-dream-bg rounded-xl px-3 py-2 break-all">
                  {`https://maven.neoforged.net/releases/net/neoforged/neoforge/${neoforgeVersion}/neoforge-${neoforgeVersion}-installer.jar`}
                </div>
              )}
            </div>
          )}

          {/* Forge バージョン */}
          {isForge && (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                {t('servers.forge_version')} {forgeLoading && <span className="text-gray-300 ml-1">{t('servers.version_loading')}</span>}
              </label>
              {forgeVersions.versions.length > 0 ? (
                <select value={forgeVersion} onChange={e => setForgeVersion(e.target.value)} className={INPUT_CLS}>
                  {forgeVersions.versions.map(v => (
                    <option key={v} value={v}>
                      {v}{v === forgeVersions.recommended ? ` ⭐${t('servers.forge_recommended')}` : ''}{v === forgeVersions.latest && v !== forgeVersions.recommended ? ` ${t('servers.forge_latest')}` : ''}
                    </option>
                  ))}
                </select>
              ) : (
                <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                  {forgeLoading ? t('servers.version_loading') : t('servers.forge_hint')}
                </div>
              )}
            </div>
          )}

          {/* Paper ビルド */}
          {isPaper && (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                {t('servers.paper_build')} {paperLoading && <span className="text-gray-300 ml-1">{t('servers.version_loading')}</span>}
              </label>
              {paperBuilds.length > 0 ? (
                <select value={paperBuild} onChange={e => setPaperBuild(e.target.value)} className={INPUT_CLS}>
                  {paperBuilds.map(b => (
                    <option key={b.build} value={String(b.build)}>#{b.build}{b.promoted ? ` ★${t('servers.paper_recommended')}` : ''} [{b.channel}]</option>
                  ))}
                </select>
              ) : (
                <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                  {paperLoading ? t('servers.version_loading') : t('servers.paper_hint')}
                </div>
              )}
            </div>
          )}

          {/* ── Fabric 3-tier バージョン選択 ───────────────────────── */}
          {isFabric && (
            <div className="space-y-3 p-3 rounded-2xl bg-pastel-blue/5 border-2 border-pastel-blue/20">
              <div className="flex items-center gap-2">
                <span className="text-xs font-black text-pastel-blue uppercase tracking-wide">Fabric</span>
                {fabricLoading && (
                  <span className="text-xs text-gray-400 flex items-center gap-1">
                    <RefreshCw size={10} className="animate-spin" /> {t('servers.version_loading')}
                  </span>
                )}
              </div>

              {/* Loader バージョン */}
              <div>
                <label className="text-xs font-bold text-gray-500 mb-1 block flex items-center justify-between">
                  <span>{t('servers.fabric_loader_version')}</span>
                  <label className="flex items-center gap-1 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={showFabricUnstable}
                      onChange={e => setShowFabricUnstable(e.target.checked)}
                      className="w-3 h-3 rounded accent-pastel-pink"
                    />
                    <span className="text-[10px] text-gray-400 font-normal">{t('servers.show_unstable')}</span>
                  </label>
                </label>
                {fabricLoaders.length > 0 ? (
                  <select value={fabricLoaderVer} onChange={e => setFabricLoaderVer(e.target.value)} className={INPUT_CLS}>
                    {fabricLoaders.filter(l => showFabricUnstable || l.stable).map(l => (
                      <option key={l.version} value={l.version}>
                        {/* [改修-i18n] ハードコードされていた英語ラベル
                            ' (unstable)' を i18n キー化 (ja: 不安定版)。 */}
                        {l.version}{l.stable ? '' : ` (${t('servers.unstable_label')})`}
                      </option>
                    ))}
                  </select>
                ) : (
                  <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                    {fabricLoading ? t('servers.version_loading') : t('servers.fabric_loader_hint')}
                  </div>
                )}
              </div>

              {/* Installer バージョン */}
              <div>
                <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.fabric_installer_version')}</label>
                {fabricInstallers.length > 0 ? (
                  <select value={fabricInstallerVer} onChange={e => setFabricInstallerVer(e.target.value)} className={INPUT_CLS}>
                    {fabricInstallers.map(i => (
                      <option key={i.version} value={i.version}>
                        {/* [改修-i18n] 同上。Installer 側も i18n キー化。 */}
                        {i.version}{i.stable ? '' : ` (${t('servers.unstable_label')})`}
                      </option>
                    ))}
                  </select>
                ) : (
                  <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                    {fabricLoading ? t('servers.version_loading') : t('servers.fabric_installer_hint')}
                  </div>
                )}
              </div>

              {/* URL プレビュー */}
              {fabricLoaderVer && fabricInstallerVer && form.mc_version && (
                <div className="text-xs font-mono text-gray-400 bg-gray-100 dark:bg-dream-bg rounded-xl px-3 py-2 break-all">
                  {`https://meta.fabricmc.net/v2/versions/loader/${form.mc_version}/${fabricLoaderVer}/${fabricInstallerVer}/server/jar`}
                </div>
              )}
            </div>
          )}

          {/* メモリ / ポート */}
          <div className="grid grid-cols-3 gap-4">
            {!isBedrock && <>
              <div>
                <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.max_memory')}</label>
                <input value={form.max_memory} onChange={e => setForm({ ...form, max_memory: e.target.value })} placeholder="2G" className={INPUT_CLS} />
              </div>
              <div>
                <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.min_memory')}</label>
                <input value={form.min_memory} onChange={e => setForm({ ...form, min_memory: e.target.value })} placeholder="1G" className={INPUT_CLS} />
              </div>
            </>}
            <div className={isBedrock ? '' : ''}>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                {/* [改修④] Bedrock は IPv4/IPv6 を明示し、別々に設定できるようにする */}
                {isBedrock ? t('servers.port_ipv4') : t('servers.port')} {isBedrock ? t('servers.port_default_bedrock') : t('servers.port_default_java')}
              </label>
              <input type="number" value={form.port} onChange={e => setForm({ ...form, port: e.target.value })} placeholder={t('servers.port_auto')} className={INPUT_CLS} />
            </div>
            {isBedrock && (
              <div>
                <label className="text-xs font-bold text-gray-500 mb-1 block">
                  {t('servers.port_ipv6')} {t('servers.port_default_bedrock_v6')}
                </label>
                <input type="number" value={form.port_secondary} onChange={e => setForm({ ...form, port_secondary: e.target.value })} placeholder={t('servers.port_auto')} className={INPUT_CLS} />
              </div>
            )}
          </div>

          {/* [改修④] Java 版は query.port も別途設定できるようにする */}
          {!isBedrock && (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.query_port')}</label>
              <input type="number" value={form.port_secondary} onChange={e => setForm({ ...form, port_secondary: e.target.value })} placeholder={t('servers.query_port_auto')} className={INPUT_CLS} />
              <p className="text-xs text-gray-400 mt-1">{t('servers.query_port_hint')}</p>
            </div>
          )}

          {!isBedrock && (
            <div className="flex items-center gap-3">
              <input type="checkbox" id="auto_restart" checked={form.auto_restart} onChange={e => setForm({ ...form, auto_restart: e.target.checked })} className="w-4 h-4 rounded" />
              <label htmlFor="auto_restart" className="text-sm font-semibold text-gray-600 dark:text-gray-300">{t('servers.auto_restart')}</label>
            </div>
          )}

          <motion.button type="submit"
            disabled={loading || versionsLoading || (isFabric && fabricLoading) || (isNeoForge && neoforgeLoading)}
            whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-70">
            {loading ? t('common.creating') : t('servers.create_btn')}
          </motion.button>
        </form>
      </motion.div>
    </motion.div>
  )
}

// ────────────────────────────── ImportModal ──────────────────────────────────
// [TSK-01〜TSK-05] ImportModal 全面刷新:
//   - TSK-01: MC バージョンは共通コンポーネント McVersionSelector の <select> 化
//     (フリーテキスト入力を廃止し、新規作成モーダルと UI を統一)。
//   - TSK-02: "directory" タブを「孤児サーバー再登録」タブへ置き換え
//     (バックエンドが SERVERS_DIR を走査した候補リストから選択。手入力パス廃止)。
//   - TSK-03: ZIP インポートは非同期契約 (HTTP 202) となり、送信後はモーダルを
//     閉じるだけ。進捗は通知センター / ServerCard (type === 'import') が表示する。
//   - TSK-04: "folder" タブ新設 (webkitdirectory によるフォルダ丸ごとアップロード)。
//   - TSK-05: Bedrock 選択時はメモリ入力欄を DOM から除外しヒント文言を表示。
type OrphanItem = {
  directory: string
  name: string
  detected_server_type: string
  detected_mc_version: string | null
  size_bytes: number
  mtime_iso: string | null
}

function ImportModal({ onClose, onImported }: { onClose: () => void; onImported: () => void }) {
  const { t, lang } = useI18n()
  const [mode, setMode]       = useState<'orphan' | 'zip' | 'folder'>('orphan')
  const [loading, setLoading] = useState(false)
  const [zipFile, setZipFile] = useState<File | null>(null)
  const [folderFiles, setFolderFiles] = useState<File[]>([])
  const [versionsLoading, setVersionsLoading] = useState(true)
  const [form, setForm] = useState({
    name: '', display_name: '',
    server_type: 'vanilla', mc_version: '',
    max_memory: '2G', min_memory: '1G', port: '', port_secondary: '',
  })
  // [TSK-01] Vanilla / Fabric 用スナップショットトグル (CreateModal と同じ条件)。
  const [showSnapshot, setShowSnapshot] = useState(false)
  // [TSK-02] 孤児サーバー候補リスト
  const [orphans, setOrphans] = useState<OrphanItem[] | null>(null)
  const [orphanError, setOrphanError] = useState(false)
  const [selectedOrphan, setSelectedOrphan] = useState<OrphanItem | null>(null)

  const isBedrock = form.server_type === 'bedrock'

  // [TSK-02] "orphan" タブを開いた初回に候補をフェッチする。
  useEffect(() => {
    if (mode !== 'orphan' || orphans !== null) return
    let cancelled = false
    serverApi.listOrphans()
      .then(res => { if (!cancelled) setOrphans(res.data?.orphans || []) })
      .catch(() => { if (!cancelled) { setOrphans([]); setOrphanError(true) } })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode])

  // [TSK-02] 孤児選択時: 名前・種別を自動入力し、検出 MC バージョンがあれば
  // デフォルト選択する (無ければ McVersionSelector が最新リリースを選ぶ)。
  const selectOrphan = (o: OrphanItem) => {
    setSelectedOrphan(o)
    setForm(f => ({
      ...f,
      name: o.name,
      server_type: o.detected_server_type || 'vanilla',
      mc_version: o.detected_mc_version || f.mc_version,
    }))
  }

  // 送信共通ペイロード (ポートは空欄=自動のため undefined 化)
  const buildParams = () => ({
    name: form.name.trim(),
    display_name: form.display_name.trim(),
    server_type: form.server_type,
    mc_version: form.mc_version,
    port: form.port ? Number(form.port) : undefined,
    port_secondary: form.port_secondary ? Number(form.port_secondary) : undefined,
    // [TSK-05] Bedrock はバックエンドでも無視されるが、フロント側でも送らない。
    max_memory: isBedrock ? undefined : form.max_memory,
    min_memory: isBedrock ? undefined : form.min_memory,
  })

  // [TSK-02] 孤児サーバー再登録 (旧 directory API ではなく新 /import/orphan を使用)
  const submitOrphan = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedOrphan) { toast.error(t('servers.import_orphan_select')); return }
    setLoading(true)
    try {
      await api.post('/servers/import/orphan', { ...buildParams(), directory: selectedOrphan.directory })
      toast.success(t('servers.import_success'))
      onImported(); onClose()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('servers.import_error'), t))
    } finally { setLoading(false) }
  }

  // [TSK-03] ZIP インポート (非同期: HTTP 202 + task_id。進捗は通知センターへ委譲)
  const submitZip = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!zipFile) { toast.error(t('servers.import_no_zip')); return }
    setLoading(true)
    try {
      const fd = new FormData()
      fd.append('file', zipFile)
      fd.append('name', form.name.trim())
      fd.append('display_name', form.display_name.trim())
      fd.append('server_type', form.server_type)
      fd.append('mc_version', form.mc_version)
      if (form.port) fd.append('port', String(Number(form.port)))
      if (form.port_secondary) fd.append('port_secondary', String(Number(form.port_secondary)))
      if (!isBedrock) {
        fd.append('max_memory', form.max_memory)
        fd.append('min_memory', form.min_memory)
      }
      await serverApi.startZipImport(fd)
      toast.success(t('servers.import_zip_queued'))
      // タスクが即座に表示されるようカスタムイベント + 通知ストア即時反映
      window.dispatchEvent(new CustomEvent('task-started'))
      refreshNotificationsNow()
      onImported(); onClose()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('servers.import_error'), t))
    } finally { setLoading(false) }
  }

  // [TSK-04] フォルダアップロード (start → upload × N → finalize)
  const submitFolder = async (e: React.FormEvent) => {
    e.preventDefault()
    if (folderFiles.length === 0) { toast.error(t('servers.import_no_folder')); return }
    setLoading(true)
    try {
      const { data: init } = await serverApi.startFolderImport({
        ...buildParams(),
        total_files: folderFiles.length,
      })
      const upload_id: string = init.upload_id
      const files = folderFiles.slice()
      // 並列 4 ワーカーで逐次キュー消化 (ブラウザ負荷とサーバー負荷のバランス)。
      const CONCURRENCY = 4
      const queue = files.slice()
      const worker = async () => {
        while (queue.length) {
          const f = queue.shift()!
          // Windows ブラウザでバックスラッシュが混入し得るため POSIX スラッシュへ正規化。
          const rel = ((f as any).webkitRelativePath || f.name).replaceAll('\\', '/')
          const fd = new FormData()
          fd.append('upload_id', upload_id)
          fd.append('relative_path', rel)
          fd.append('file', f)
          await serverApi.uploadFolderChunk(fd)
        }
      }
      await Promise.all(Array.from({ length: CONCURRENCY }, worker))
      await serverApi.finalizeFolderImport({ upload_id, total_files: files.length })
      toast.success(t('servers.import_folder_queued'))
      window.dispatchEvent(new CustomEvent('task-started'))
      refreshNotificationsNow()
      onImported(); onClose()
    } catch (e: any) {
      toast.error(extractErrorMessage(e, t('servers.import_error'), t))
    } finally { setLoading(false) }
  }

  const onSubmit = mode === 'orphan' ? submitOrphan : mode === 'zip' ? submitZip : submitFolder

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] overflow-y-auto">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-2">{t('servers.import_modal_title')}</h2>
        <p className="text-sm text-gray-400 mb-5">{t('servers.import_modal_desc')}</p>

        {/* [TSK-02/TSK-04] タブ: 孤児再登録 / ZIP / フォルダ (旧 "directory" 手入力は廃止) */}
        <div className="flex gap-2 mb-5 p-1 bg-pastel-blue/10 rounded-2xl">
          {(['orphan', 'zip', 'folder'] as const).map(m => (
            <button key={m} onClick={() => setMode(m)}
              className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-xl font-bold text-sm transition-all ${mode === m ? 'bg-white dark:bg-dream-surface shadow-btn text-gray-700 dark:text-white' : 'text-gray-400 hover:text-gray-600'}`}>
              {m === 'orphan'
                ? <><FolderOpen size={14} /> {t('servers.import_tab_orphan')}</>
                : m === 'zip'
                  ? <><Upload size={14} /> {t('servers.import_tab_zip')}</>
                  : <><FolderUp size={14} /> {t('servers.import_tab_folder')}</>
              }
            </button>
          ))}
        </div>

        <form onSubmit={onSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.server_name')} *</label>
              <input required value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="my-server" className={INPUT_CLS} />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.display_name')}</label>
              <input value={form.display_name} onChange={e => setForm(f => ({ ...f, display_name: e.target.value }))} placeholder="My Server" className={INPUT_CLS} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.server_type')}</label>
              <select value={form.server_type} onChange={e => setForm(f => ({ ...f, server_type: e.target.value }))} className={INPUT_CLS}>
                {SERVER_TYPES.map(t2 => <option key={t2} value={t2}>{t(`server.type.${t2}`) || t2}</option>)}
              </select>
            </div>
            {/* [TSK-01] MC バージョン: フリーテキスト廃止し共通セレクタへ置換 */}
            <McVersionSelector
              value={form.mc_version}
              serverType={form.server_type}
              onChange={v => setForm(f => ({ ...f, mc_version: v }))}
              showSnapshot={showSnapshot}
              setShowSnapshot={setShowSnapshot}
              onLoadingChange={setVersionsLoading}
            />
          </div>

          {/* [TSK-05] Bedrock ではメモリ列を DOM から除外し、ポート 2 列のみ表示 */}
          <div className={`grid gap-3 ${isBedrock ? 'grid-cols-2' : 'grid-cols-3'}`}>
            {!isBedrock && <>
              <div><label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.max_memory')}</label><input value={form.max_memory} onChange={e => setForm(f => ({ ...f, max_memory: e.target.value }))} placeholder="2G" className={INPUT_CLS} /></div>
              <div><label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.min_memory')}</label><input value={form.min_memory} onChange={e => setForm(f => ({ ...f, min_memory: e.target.value }))} placeholder="1G" className={INPUT_CLS} /></div>
            </>}
            <div><label className="text-xs font-bold text-gray-500 mb-1 block">{isBedrock ? t('servers.port_ipv4') : t('servers.port')}</label><input type="number" value={form.port} onChange={e => setForm(f => ({ ...f, port: e.target.value }))} placeholder={t('servers.port_auto')} className={INPUT_CLS} /></div>
            <div><label className="text-xs font-bold text-gray-500 mb-1 block">{isBedrock ? t('servers.port_ipv6') : t('servers.query_port')}</label><input type="number" value={form.port_secondary} onChange={e => setForm(f => ({ ...f, port_secondary: e.target.value }))} placeholder={t('servers.port_auto')} className={INPUT_CLS} /></div>
          </div>
          {isBedrock && (
            <p className="text-xs text-gray-400">{t('servers.memory_not_required_bedrock')}</p>
          )}

          {mode === 'orphan' ? (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.import_orphan_title')}</label>
              <p className="text-xs text-gray-400 mb-2">{t('servers.import_orphan_desc')}</p>
              {orphanError ? (
                <div className="px-3 py-2.5 rounded-xl bg-red-50 dark:bg-red-900/20 text-red-500 text-sm font-semibold">
                  {t('servers.import_orphan_scan_error')}
                </div>
              ) : orphans === null ? (
                <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">{t('common.loading')}</div>
              ) : orphans.length === 0 ? (
                <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                  {t('servers.import_orphan_empty')}
                </div>
              ) : (
                <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                  {orphans.map(o => {
                    const selected = selectedOrphan?.directory === o.directory
                    return (
                      <button type="button" key={o.directory} onClick={() => selectOrphan(o)}
                        className={`w-full text-left px-3 py-2.5 rounded-xl border-2 transition-colors ${selected ? 'border-pastel-blue bg-pastel-blue/10' : 'border-gray-200 dark:border-dream-border hover:border-pastel-blue/60'}`}>
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-sm text-gray-700 dark:text-gray-200 truncate font-mono">{o.name}</span>
                          {selected && <span className="text-xs font-black text-blue-500 flex-shrink-0">{t('servers.import_orphan_select')}</span>}
                        </div>
                        <div className="text-[11px] text-gray-400 mt-0.5 flex flex-wrap gap-x-3 gap-y-0.5">
                          <span>{t('servers.import_orphan_detected_type', { type: t(`server.type.${o.detected_server_type}`) || o.detected_server_type })}</span>
                          {o.detected_mc_version && <span>{t('servers.import_orphan_detected_version', { version: o.detected_mc_version })}</span>}
                          <span>{t('servers.import_orphan_size', { size: formatBytes(o.size_bytes) })}</span>
                          {o.mtime_iso && <span>{t('servers.import_orphan_mtime', { time: new Date(o.mtime_iso).toLocaleString(lang.startsWith('ja') ? 'ja-JP' : 'en-US') })}</span>}
                        </div>
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
          ) : mode === 'zip' ? (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.import_zip_label')} *</label>
              <label className={`flex items-center gap-3 cursor-pointer px-4 py-3 rounded-xl border-2 ${zipFile ? 'border-pastel-blue bg-pastel-blue/10' : 'border-dashed border-gray-300 dark:border-dream-border hover:border-pastel-blue'} transition-colors`}>
                <Upload size={17} className={zipFile ? 'text-blue-500' : 'text-gray-400'} />
                <span className={`text-sm font-semibold ${zipFile ? 'text-blue-600 dark:text-blue-400' : 'text-gray-400'}`}>
                  {zipFile ? zipFile.name : t('servers.import_zip_click')}
                </span>
                <input type="file" accept=".zip" className="hidden" onChange={e => setZipFile(e.target.files?.[0] || null)} />
              </label>
            </div>
          ) : (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.import_tab_folder')} *</label>
              {/* [TSK-04] webkitdirectory でフォルダ丸ごと選択 (Windows/Chrome では
                  webkitRelativePath にバックスラッシュが混ざり得るため送信時に正規化) */}
              <label className={`flex items-center gap-3 cursor-pointer px-4 py-3 rounded-xl border-2 ${folderFiles.length > 0 ? 'border-pastel-blue bg-pastel-blue/10' : 'border-dashed border-gray-300 dark:border-dream-border hover:border-pastel-blue'} transition-colors`}>
                <FolderUp size={17} className={folderFiles.length > 0 ? 'text-blue-500' : 'text-gray-400'} />
                <span className={`text-sm font-semibold ${folderFiles.length > 0 ? 'text-blue-600 dark:text-blue-400' : 'text-gray-400'}`}>
                  {folderFiles.length > 0
                    ? t('servers.import_folder_selected', { count: folderFiles.length })
                    : t('servers.import_folder_click')}
                </span>
                <input
                  type="file"
                  className="hidden"
                  // @ts-expect-error webkitdirectory は React の型定義に無い非標準属性
                  webkitdirectory=""
                  multiple
                  onChange={e => setFolderFiles(Array.from(e.target.files || []))}
                />
              </label>
            </div>
          )}

          <motion.button type="submit" disabled={loading || versionsLoading || (mode === 'orphan' && !selectedOrphan)} whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-70 flex items-center justify-center gap-2">
            <HardDriveDownload size={17} />
            {loading ? t('common.importing') : t('servers.import_btn')}
          </motion.button>
        </form>
      </motion.div>
    </motion.div>
  )
}


// ────────────────────────────── ServersPage ──────────────────────────────────
export default function ServersPage() {
  const { t } = useI18n()
  // [今回追加] 新規作成 / インポートボタンは server.create 権限保持時のみ表示。
  // (API 側でも require_permission("server.create") が強制するため二重防御)
  const { hasPermission } = useAuth()
  const canCreate = hasPermission(PERM.SERVER_CREATE)
  const [servers, setServers]           = useState<MinecraftServer[]>([])
  const [showCreate, setShowCreate]     = useState(false)
  const [showImport, setShowImport]     = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<MinecraftServer | null>(null)
  const [loading, setLoading]           = useState(true)

  // [F-122] t を load の依存から外すため ref 経由で参照する。
  // 言語辞書の再取得 (ログイン後の applyLang 等) で t が再生成されても
  // load は再生成されず、useEffect の不要再実行 (= トースト 2 連発の第 2 因)
  // を防ぐ (AppLayout.tsx の routerRef と同じ tRef パターン)。
  const tRef = useRef(t)
  tRef.current = t
  // [F-121] 同一失敗連鎖中はエラートーストを 1 回だけに制御する
  // (取得成功でリセット。8 秒インターバルは silent=true のまま維持)。
  const lastErrorToastRef = useRef(false)

  const load = useCallback(async (silent = false) => {
    try {
      const res = await serverApi.list()
      setServers(res.data)
      lastErrorToastRef.current = false
    } catch {
      if (!silent && !lastErrorToastRef.current) {
        lastErrorToastRef.current = true
        toast.error(tRef.current('servers.load_error'))
      }
    } finally { setLoading(false) }
  }, [])

  useEffect(() => {
    load(false)
    const timer = setInterval(() => load(true), 8000)
    return () => clearInterval(timer)
  }, [load])

  const ghostCount = servers.filter(s => (s as any).status === 'lost').length

  return (
    <AppLayout requiredPermission="menu.servers.read" title={t('servers.title')}>
      <div className="space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-3">
            <p className="text-sm text-gray-500 font-semibold">{servers.length} {t('servers.server_count')}</p>
            {ghostCount > 0 && (
              <span className="flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full bg-orange-100 text-orange-600">
                <AlertTriangle size={12} /> {ghostCount} {t('servers.ghost_servers')}
              </span>
            )}
          </div>
          <div className="flex gap-2 flex-wrap">
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => load(false)}
              className="p-2.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/30 shadow-sm">
              <RefreshCw size={16} className="text-gray-500" />
            </motion.button>
            {/* [今回追加] インポート/新規作成は server.create 権限保持時のみ表示 */}
            {canCreate && (
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowImport(true)}
              className="flex items-center gap-2 px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 font-bold text-sm hover:bg-pastel-blue/10 transition-colors">
              <HardDriveDownload size={15} /> {t('servers.import_server')}
            </motion.button>
            )}
            {canCreate && (
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)}
              className="flex items-center gap-2 px-4 py-2.5 btn-puffy text-gray-700 font-bold text-sm">
              <Plus size={16} /> {t('servers.add_server')}
            </motion.button>
            )}
          </div>
        </div>

        {loading ? (
          <div className="text-center py-20 text-gray-400">{t('common.loading')}</div>
        ) : servers.length === 0 ? (
          <div className="card-puffy p-16 text-center">
            {/* [TSK-03] alt のハードコード英語を廃止し i18n キー common.logo_alt を適用 */}
            <img src="/images/logo.svg" alt={t('common.logo_alt')} className="mx-auto mb-4 h-16 w-16" />
            <h3 className="text-xl font-black text-gray-700 dark:text-white mb-2">{t('servers.no_servers')}</h3>
            <p className="text-gray-400 mb-6">{t('servers.no_servers_hint')}</p>
            <div className="flex gap-3 justify-center flex-wrap">
              {/* [今回追加] 空状態の導線も server.create 権限保持時のみ表示 */}
              {canCreate && (
              <>
              <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)} className="btn-puffy px-8 py-3 font-black text-gray-700">
                {t('servers.add_first')}
              </motion.button>
              <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowImport(true)}
                className="px-8 py-3 rounded-2xl border-2 border-pastel-blue/40 font-black text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 transition-colors">
                {t('servers.import_existing')}
              </motion.button>
              </>
              )}
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
            <AnimatePresence>
              {servers.map(s => (
                <ServerCard key={s.id} server={s} onRefresh={() => load(true)} onDelete={() => setDeleteTarget(s)} />
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>

      <AnimatePresence>
        {showCreate   && <CreateModal onClose={() => setShowCreate(false)} onCreated={() => load(false)} />}
        {showImport   && <ImportModal onClose={() => setShowImport(false)} onImported={() => load(false)} />}
        {deleteTarget && <DeleteModal server={deleteTarget} onClose={() => setDeleteTarget(null)} onDeleted={() => load(false)} />}
      </AnimatePresence>
    </AppLayout>
  )
}
