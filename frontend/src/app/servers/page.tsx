'use client'
import { useEffect, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import ServerCard from '@/components/server/ServerCard'
import { serverApi } from '@/lib/api'
import api from '@/lib/api'
import { MinecraftServer } from '@/types'
import { Plus, RefreshCw, X, Trash2, AlertTriangle, HardDriveDownload, FolderOpen, Upload } from 'lucide-react'
import toast from 'react-hot-toast'
import { useI18n } from '@/contexts/I18nContext'

const SERVER_TYPES = ['vanilla', 'paper', 'forge', 'fabric', 'bedrock'] as const
const INPUT_CLS = 'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm'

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
      toast.success(`「${server.display_name || server.name}」${t('servers.delete_success')}`)
      onDeleted(); onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || t('servers.delete_error'))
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
  const [form, setForm] = useState({
    name: '', display_name: '', server_type: 'vanilla',
    mc_version: '', max_memory: '2G', min_memory: '1G',
    port: '', motd: 'A Minecraft Server powered by Sector-Tail',
    auto_restart: false,
  })
  const [loading, setLoading]                 = useState(false)
  const [mcVersions, setMcVersions]           = useState<string[]>([])
  const [versionsLoading, setVersionsLoading] = useState(true)

  // Forge
  const [forgeVersions, setForgeVersions] = useState<{ latest: string | null; recommended: string | null; versions: string[] }>({ latest: null, recommended: null, versions: [] })
  const [forgeVersion, setForgeVersion]   = useState('')
  const [forgeLoading, setForgeLoading]   = useState(false)

  // Paper
  const [paperBuilds, setPaperBuilds] = useState<{ build: number; channel: string; promoted: boolean }[]>([])
  const [paperBuild, setPaperBuild]   = useState('')
  const [paperLoading, setPaperLoading] = useState(false)

  // Fabric — 3-tier version selection
  const [fabricLoaders,    setFabricLoaders]    = useState<{ version: string; stable: boolean }[]>([])
  const [fabricInstallers, setFabricInstallers] = useState<{ version: string; stable: boolean }[]>([])
  const [fabricLoaderVer,    setFabricLoaderVer]    = useState('')
  const [fabricInstallerVer, setFabricInstallerVer] = useState('')
  const [fabricLoading, setFabricLoading] = useState(false)

  // Bedrock — manual URL fallback
  const [bedrockManualUrl, setBedrockManualUrl] = useState('')
  const [showBedrockManual, setShowBedrockManual] = useState(false)

  const isBedrock = form.server_type === 'bedrock'
  const isForge   = form.server_type === 'forge'
  const isPaper   = form.server_type === 'paper'
  const isFabric  = form.server_type === 'fabric'

  // MC バージョン一覧
  useEffect(() => {
    serverApi.getMcVersions()
      .then(res => {
        const { versions, latest } = res.data
        setMcVersions(versions)
        setForm(f => ({ ...f, mc_version: latest || versions[0] || '1.21.4' }))
      })
      .catch(() => {
        const fallback = ['1.21.4', '1.21.1', '1.20.4', '1.20.1', '1.19.4', '1.18.2']
        setMcVersions(fallback)
        setForm(f => ({ ...f, mc_version: fallback[0] }))
      })
      .finally(() => setVersionsLoading(false))
  }, [])

  // Forge バージョン一覧
  useEffect(() => {
    if (!isForge || !form.mc_version) return
    setForgeLoading(true)
    api.get(`/servers/forge-versions?mc_version=${form.mc_version}`)
      .then(res => {
        setForgeVersions(res.data)
        setForgeVersion(res.data.recommended || res.data.latest || res.data.versions[0] || '')
      })
      .catch(() => setForgeVersions({ latest: null, recommended: null, versions: [] }))
      .finally(() => setForgeLoading(false))
  }, [isForge, form.mc_version])

  // Paper ビルド一覧
  useEffect(() => {
    if (!isPaper || !form.mc_version) return
    setPaperLoading(true)
    api.get(`/servers/paper-builds?mc_version=${form.mc_version}`)
      .then(res => {
        setPaperBuilds(res.data.builds || [])
        setPaperBuild(String(res.data.latest || ''))
      })
      .catch(() => setPaperBuilds([]))
      .finally(() => setPaperLoading(false))
  }, [isPaper, form.mc_version])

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
      const payload: any = { ...form, port: form.port ? Number(form.port) : undefined }
      if (isForge && forgeVersion) {
        payload.forge_version = forgeVersion
        payload.jar_file = `forge-${form.mc_version}-${forgeVersion}-installer.jar`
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
      await serverApi.create(payload)
      toast.success(t('servers.create_success'))
      onCreated(); onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || t('common.error'))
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
              <input required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="my-server" className={INPUT_CLS} />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.display_name')}</label>
              <input value={form.display_name} onChange={e => setForm({ ...form, display_name: e.target.value })} placeholder="My Server" className={INPUT_CLS} />
            </div>
          </div>

          {/* 種別 / MCバージョン */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.server_type')}</label>
              <select value={form.server_type} onChange={e => setForm({ ...form, server_type: e.target.value })} className={INPUT_CLS}>
                {SERVER_TYPES.map(t2 => <option key={t2} value={t2}>{t2}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                {t('servers.mc_version')} {versionsLoading && <span className="text-gray-300 ml-1">{t('servers.version_loading')}</span>}
                {isBedrock && <span className="text-blue-400 ml-1">{t('servers.bedrock_auto')}</span>}
              </label>
              {isBedrock ? (
                <div className="px-3 py-2.5 rounded-xl border-2 border-pastel-blue/20 bg-pastel-blue/10 text-gray-400 text-sm flex items-center justify-between gap-2"><span>{t('servers.bedrock_auto_download')}</span><button type="button" onClick={() => setShowBedrockManual(v => !v)} className="text-xs font-bold text-pastel-pink hover:text-pink-600 underline underline-offset-2 flex-shrink-0">{showBedrockManual ? t('servers.bedrock_hide_manual') : t('servers.bedrock_use_manual')}</button></div>
              ) : mcVersions.length > 0 ? (
                <select value={form.mc_version} onChange={e => setForm({ ...form, mc_version: e.target.value })} className={INPUT_CLS}>
                  {mcVersions.map(v => <option key={v} value={v}>{v}</option>)}
                </select>
              ) : (
                <input value={form.mc_version} onChange={e => setForm({ ...form, mc_version: e.target.value })} placeholder="1.21.4" className={INPUT_CLS} />
              )}
            </div>
          </div>

          {/* Bedrock 手動 URL 入力フォールバック */}
          {isBedrock && showBedrockManual && (
            <div className="space-y-2 p-4 rounded-2xl border-2 border-pastel-pink/30 bg-pastel-pink/5">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-xs font-black text-pastel-pink uppercase tracking-wide">
                  {t('servers.bedrock_manual_title')}
                </span>
              </div>
              <p className="text-xs text-gray-400">{t('servers.bedrock_manual_hint')}</p>
              <input
                type="url"
                value={bedrockManualUrl}
                onChange={e => setBedrockManualUrl(e.target.value)}
                placeholder={t('servers.bedrock_manual_placeholder')}
                className={INPUT_CLS + ' font-mono text-xs'}
              />
              <p className="text-xs text-gray-400 opacity-70">
                {t('servers.bedrock_manual_example')}
              </p>
              {bedrockManualUrl.trim() && (
                <div className="flex items-center gap-1.5 text-xs text-green-600 dark:text-green-400 font-semibold">
                  <span className="w-1.5 h-1.5 rounded-full bg-green-500" />
                  {t('servers.bedrock_manual_ready')}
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
                      {v}{v === forgeVersions.recommended ? ' ⭐推奨' : ''}{v === forgeVersions.latest && v !== forgeVersions.recommended ? ' 最新' : ''}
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
                    <option key={b.build} value={String(b.build)}>#{b.build}{b.promoted ? ' ★推奨' : ''} [{b.channel}]</option>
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
                <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.fabric_loader_version')}</label>
                {fabricLoaders.length > 0 ? (
                  <select value={fabricLoaderVer} onChange={e => setFabricLoaderVer(e.target.value)} className={INPUT_CLS}>
                    {fabricLoaders.map(l => (
                      <option key={l.version} value={l.version}>
                        {l.version}{l.stable ? '' : ' (unstable)'}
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
                        {i.version}{i.stable ? '' : ' (unstable)'}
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
            <div className={isBedrock ? 'col-span-3' : ''}>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                {t('servers.port')} {isBedrock ? t('servers.port_default_bedrock') : t('servers.port_default_java')}
              </label>
              <input type="number" value={form.port} onChange={e => setForm({ ...form, port: e.target.value })} placeholder={t('servers.port_auto')} className={INPUT_CLS} />
            </div>
          </div>

          {!isBedrock && (
            <div className="flex items-center gap-3">
              <input type="checkbox" id="auto_restart" checked={form.auto_restart} onChange={e => setForm({ ...form, auto_restart: e.target.checked })} className="w-4 h-4 rounded" />
              <label htmlFor="auto_restart" className="text-sm font-semibold text-gray-600 dark:text-gray-300">{t('servers.auto_restart')}</label>
            </div>
          )}

          <motion.button type="submit"
            disabled={loading || versionsLoading || (isFabric && fabricLoading)}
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
function ImportModal({ onClose, onImported }: { onClose: () => void; onImported: () => void }) {
  const { t } = useI18n()
  const [mode, setMode]     = useState<'directory' | 'zip'>('directory')
  const [loading, setLoading] = useState(false)
  const [zipFile, setZipFile] = useState<File | null>(null)
  const [form, setForm] = useState({
    directory: '', name: '', display_name: '',
    server_type: 'vanilla', mc_version: '1.21.4',
    max_memory: '2G', min_memory: '1G', port: '',
  })

  const submitDirectory = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      await api.post('/servers/import/directory', { ...form, port: form.port ? Number(form.port) : undefined })
      toast.success(t('servers.import_success'))
      onImported(); onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || t('servers.import_error'))
    } finally { setLoading(false) }
  }

  const submitZip = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!zipFile) { toast.error(t('servers.import_no_zip')); return }
    setLoading(true)
    try {
      const fd = new FormData()
      fd.append('file', zipFile)
      Object.entries(form).forEach(([k, v]) => { if (v) fd.append(k, String(v)) })
      await api.post('/servers/import/zip', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      toast.success(t('servers.import_zip_success'))
      onImported(); onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || t('servers.import_error'))
    } finally { setLoading(false) }
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] overflow-y-auto">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-2">{t('servers.import_modal_title')}</h2>
        <p className="text-sm text-gray-400 mb-5">{t('servers.import_modal_desc')}</p>

        <div className="flex gap-2 mb-5 p-1 bg-pastel-blue/10 rounded-2xl">
          {(['directory', 'zip'] as const).map(m => (
            <button key={m} onClick={() => setMode(m)}
              className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-xl font-bold text-sm transition-all ${mode === m ? 'bg-white dark:bg-dream-surface shadow-btn text-gray-700 dark:text-white' : 'text-gray-400 hover:text-gray-600'}`}>
              {m === 'directory'
                ? <><FolderOpen size={14} /> {t('servers.import_tab_dir')}</>
                : <><Upload size={14} /> {t('servers.import_tab_zip')}</>
              }
            </button>
          ))}
        </div>

        <form onSubmit={mode === 'directory' ? submitDirectory : submitZip} className="space-y-4">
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
                {SERVER_TYPES.map(t2 => <option key={t2} value={t2}>{t2}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.mc_version')}</label>
              <input value={form.mc_version} onChange={e => setForm(f => ({ ...f, mc_version: e.target.value }))} placeholder="1.21.4" className={INPUT_CLS} />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.max_memory')}</label><input value={form.max_memory} onChange={e => setForm(f => ({ ...f, max_memory: e.target.value }))} placeholder="2G" className={INPUT_CLS} /></div>
            <div><label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.min_memory')}</label><input value={form.min_memory} onChange={e => setForm(f => ({ ...f, min_memory: e.target.value }))} placeholder="1G" className={INPUT_CLS} /></div>
            <div><label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.port')}</label><input type="number" value={form.port} onChange={e => setForm(f => ({ ...f, port: e.target.value }))} placeholder={t('servers.port_auto')} className={INPUT_CLS} /></div>
          </div>

          {mode === 'directory' ? (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">{t('servers.import_dir_label')} *</label>
              <input required value={form.directory} onChange={e => setForm(f => ({ ...f, directory: e.target.value }))} placeholder={t('servers.import_dir_placeholder')} className={INPUT_CLS + ' font-mono'} />
              <p className="text-xs text-gray-400 mt-1">{t('servers.import_dir_hint')}</p>
            </div>
          ) : (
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
          )}

          <motion.button type="submit" disabled={loading} whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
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
  const [servers, setServers]           = useState<MinecraftServer[]>([])
  const [showCreate, setShowCreate]     = useState(false)
  const [showImport, setShowImport]     = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<MinecraftServer | null>(null)
  const [loading, setLoading]           = useState(true)

  const load = useCallback(async () => {
    try {
      const res = await serverApi.list()
      setServers(res.data)
    } catch {} finally { setLoading(false) }
  }, [])

  useEffect(() => {
    load()
    const timer = setInterval(load, 8000)
    return () => clearInterval(timer)
  }, [load])

  const ghostCount = servers.filter(s => (s as any).status === 'lost').length

  return (
    <AppLayout title={t('servers.title')}>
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
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={load}
              className="p-2.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/30 shadow-sm">
              <RefreshCw size={16} className="text-gray-500" />
            </motion.button>
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowImport(true)}
              className="flex items-center gap-2 px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 bg-white dark:bg-dream-surface text-gray-600 dark:text-gray-300 font-bold text-sm hover:bg-pastel-blue/10 transition-colors">
              <HardDriveDownload size={15} /> {t('servers.import_server')}
            </motion.button>
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)}
              className="flex items-center gap-2 px-4 py-2.5 btn-puffy text-gray-700 font-bold text-sm">
              <Plus size={16} /> {t('servers.add_server')}
            </motion.button>
          </div>
        </div>

        {loading ? (
          <div className="text-center py-20 text-gray-400">{t('common.loading')}</div>
        ) : servers.length === 0 ? (
          <div className="card-puffy p-16 text-center">
            <div className="text-6xl mb-4">🌿</div>
            <h3 className="text-xl font-black text-gray-700 dark:text-white mb-2">{t('servers.no_servers')}</h3>
            <p className="text-gray-400 mb-6">{t('servers.no_servers_hint')}</p>
            <div className="flex gap-3 justify-center flex-wrap">
              <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)} className="btn-puffy px-8 py-3 font-black text-gray-700">
                {t('servers.add_first')}
              </motion.button>
              <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowImport(true)}
                className="px-8 py-3 rounded-2xl border-2 border-pastel-blue/40 font-black text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 transition-colors">
                {t('servers.import_existing')}
              </motion.button>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
            <AnimatePresence>
              {servers.map(s => (
                <ServerCard key={s.id} server={s} onRefresh={load} onDelete={() => setDeleteTarget(s)} />
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>

      <AnimatePresence>
        {showCreate   && <CreateModal onClose={() => setShowCreate(false)} onCreated={load} />}
        {showImport   && <ImportModal onClose={() => setShowImport(false)} onImported={load} />}
        {deleteTarget && <DeleteModal server={deleteTarget} onClose={() => setDeleteTarget(null)} onDeleted={load} />}
      </AnimatePresence>
    </AppLayout>
  )
}
