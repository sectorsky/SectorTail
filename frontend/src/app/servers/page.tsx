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

// Spigot を除外
const SERVER_TYPES = ['vanilla', 'paper', 'forge', 'fabric', 'bedrock'] as const

const INPUT_CLS = 'w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue text-sm'

// ──────────────────────────
// 削除確認モーダル
// ──────────────────────────
function DeleteModal({ server, onClose, onDeleted }: {
  server: MinecraftServer; onClose: () => void; onDeleted: () => void
}) {
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [loading,     setLoading]     = useState(false)

  const handleDelete = async () => {
    setLoading(true)
    try {
      await serverApi.delete(server.id, deleteFiles)
      toast.success(`「${server.display_name || server.name}」を削除しました`)
      onDeleted(); onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || '削除に失敗しました')
    } finally { setLoading(false) }
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-md p-8 relative">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <div className="flex items-center gap-3 mb-4">
          <div className="w-12 h-12 bg-red-100 rounded-2xl flex items-center justify-center">
            <AlertTriangle size={24} className="text-red-500" />
          </div>
          <div>
            <h2 className="text-xl font-black text-gray-800 dark:text-white">サーバーを削除</h2>
            <p className="text-sm text-gray-400">{server.display_name || server.name}</p>
          </div>
        </div>
        <p className="text-sm text-gray-600 dark:text-gray-300 mb-4">この操作は取り消せません。本当に削除しますか？</p>
        <label className="flex items-start gap-3 p-3 rounded-xl border-2 border-red-200 dark:border-red-900/40 bg-red-50 dark:bg-red-900/10 cursor-pointer mb-6">
          <input type="checkbox" checked={deleteFiles} onChange={e => setDeleteFiles(e.target.checked)} className="mt-0.5 w-4 h-4 rounded accent-red-500" />
          <div>
            <p className="text-sm font-bold text-red-600">サーバーファイルも完全削除する</p>
            <p className="text-xs text-red-400 mt-0.5">ワールドデータ・設定ファイルをすべて削除します（復元不可）</p>
          </div>
        </label>
        <div className="flex gap-3">
          <button onClick={onClose} className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border font-bold text-gray-500 hover:bg-gray-50 dark:hover:bg-dream-surface transition-colors">キャンセル</button>
          <motion.button whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }} onClick={handleDelete} disabled={loading}
            className="flex-1 py-2.5 rounded-2xl bg-red-500 text-white font-bold shadow-btn disabled:opacity-50 flex items-center justify-center gap-2">
            <Trash2 size={15} /> {loading ? '削除中...' : '削除する'}
          </motion.button>
        </div>
      </motion.div>
    </motion.div>
  )
}

// ──────────────────────────
// サーバー作成モーダル
// ──────────────────────────
function CreateModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    name: '', display_name: '', server_type: 'vanilla',
    mc_version: '', max_memory: '2G', min_memory: '1G',
    port: '', motd: 'A Minecraft Server powered by Sector-Tail',
    auto_restart: false,
  })
  const [loading,          setLoading]          = useState(false)
  const [mcVersions,       setMcVersions]       = useState<string[]>([])
  const [versionsLoading,  setVersionsLoading]  = useState(true)
  // Forge
  const [forgeVersions,    setForgeVersions]    = useState<{ latest: string | null; recommended: string | null; versions: string[] }>({ latest: null, recommended: null, versions: [] })
  const [forgeVersion,     setForgeVersion]     = useState('')
  const [forgeLoading,     setForgeLoading]     = useState(false)
  // Paper
  const [paperBuilds,      setPaperBuilds]      = useState<{ build: number; channel: string; promoted: boolean }[]>([])
  const [paperBuild,       setPaperBuild]       = useState('')
  const [paperLoading,     setPaperLoading]     = useState(false)

  const isBedrock = form.server_type === 'bedrock'
  const isForge   = form.server_type === 'forge'
  const isPaper   = form.server_type === 'paper'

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

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      const payload: any = {
        ...form,
        port: form.port ? Number(form.port) : undefined,
      }
      if (isForge && forgeVersion) {
        payload.forge_version = forgeVersion
        payload.jar_file = `forge-${form.mc_version}-${forgeVersion}-installer.jar`
      }
      if (isPaper && paperBuild) {
        payload.paper_build = Number(paperBuild)
        payload.jar_file = `paper-${form.mc_version}-${paperBuild}.jar`
      }
      await serverApi.create(payload)
      toast.success('サーバーを追加しました！🎉')
      onCreated(); onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'エラーが発生しました')
    } finally { setLoading(false) }
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] overflow-y-auto">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-6">➕ サーバーを追加</h2>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">サーバー名 *</label>
              <input required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} placeholder="my-server" className={INPUT_CLS} />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">表示名</label>
              <input value={form.display_name} onChange={e => setForm({ ...form, display_name: e.target.value })} placeholder="My Server" className={INPUT_CLS} />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">種別</label>
              <select value={form.server_type} onChange={e => setForm({ ...form, server_type: e.target.value })} className={INPUT_CLS}>
                {SERVER_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                MCバージョン {versionsLoading && <span className="text-gray-300 ml-1">取得中…</span>}
                {isBedrock && <span className="text-blue-400 ml-1">（常に最新を自動取得）</span>}
              </label>
              {isBedrock ? (
                <div className="px-3 py-2.5 rounded-xl border-2 border-pastel-blue/20 bg-pastel-blue/10 text-gray-400 text-sm">最新版を自動ダウンロード</div>
              ) : mcVersions.length > 0 ? (
                <select value={form.mc_version} onChange={e => setForm({ ...form, mc_version: e.target.value })} className={INPUT_CLS}>
                  {mcVersions.map(v => <option key={v} value={v}>{v}</option>)}
                </select>
              ) : (
                <input value={form.mc_version} onChange={e => setForm({ ...form, mc_version: e.target.value })} placeholder="1.21.4" className={INPUT_CLS} />
              )}
            </div>
          </div>

          {/* Forge バージョン選択 */}
          {isForge && (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                Forge バージョン {forgeLoading && <span className="text-gray-300 ml-1">取得中…</span>}
              </label>
              {forgeVersions.versions.length > 0 ? (
                <select value={forgeVersion} onChange={e => setForgeVersion(e.target.value)} className={INPUT_CLS}>
                  {forgeVersions.versions.map(v => (
                    <option key={v} value={v}>
                      {v}
                      {v === forgeVersions.recommended ? ' ⭐推奨' : ''}
                      {v === forgeVersions.latest && v !== forgeVersions.recommended ? ' 最新' : ''}
                    </option>
                  ))}
                </select>
              ) : (
                <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                  {forgeLoading ? '取得中...' : 'MCバージョンを選択するとForgeバージョンが表示されます'}
                </div>
              )}
            </div>
          )}

          {/* Paper ビルド選択 */}
          {isPaper && (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                PaperMC ビルド {paperLoading && <span className="text-gray-300 ml-1">取得中…</span>}
              </label>
              {paperBuilds.length > 0 ? (
                <select value={paperBuild} onChange={e => setPaperBuild(e.target.value)} className={INPUT_CLS}>
                  {paperBuilds.map(b => (
                    <option key={b.build} value={String(b.build)}>
                      #{b.build}{b.promoted ? ' ★推奨' : ''} [{b.channel}]
                    </option>
                  ))}
                </select>
              ) : (
                <div className="px-3 py-2.5 rounded-xl bg-pastel-blue/10 text-gray-400 text-sm">
                  {paperLoading ? '取得中...' : 'バージョンを選択するとビルド一覧が表示されます'}
                </div>
              )}
            </div>
          )}

          <div className="grid grid-cols-3 gap-4">
            {!isBedrock && <>
              <div>
                <label className="text-xs font-bold text-gray-500 mb-1 block">最大メモリ</label>
                <input value={form.max_memory} onChange={e => setForm({ ...form, max_memory: e.target.value })} placeholder="2G" className={INPUT_CLS} />
              </div>
              <div>
                <label className="text-xs font-bold text-gray-500 mb-1 block">最小メモリ</label>
                <input value={form.min_memory} onChange={e => setForm({ ...form, min_memory: e.target.value })} placeholder="1G" className={INPUT_CLS} />
              </div>
            </>}
            <div className={isBedrock ? 'col-span-3' : ''}>
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                ポート {isBedrock ? '（デフォルト 19132）' : '（デフォルト 25565）'}
              </label>
              <input type="number" value={form.port} onChange={e => setForm({ ...form, port: e.target.value })} placeholder="自動" className={INPUT_CLS} />
            </div>
          </div>

          {!isBedrock && (
            <div className="flex items-center gap-3">
              <input type="checkbox" id="auto_restart" checked={form.auto_restart} onChange={e => setForm({ ...form, auto_restart: e.target.checked })} className="w-4 h-4 rounded" />
              <label htmlFor="auto_restart" className="text-sm font-semibold text-gray-600 dark:text-gray-300">クラッシュ時に自動再起動</label>
            </div>
          )}

          <motion.button type="submit" disabled={loading || versionsLoading}
            whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-70">
            {loading ? '作成中...' : '🚀 サーバーを作成'}
          </motion.button>
        </form>
      </motion.div>
    </motion.div>
  )
}

// ──────────────────────────
// インポートモーダル
// ──────────────────────────
function ImportModal({ onClose, onImported }: { onClose: () => void; onImported: () => void }) {
  const [mode,    setMode]    = useState<'directory' | 'zip'>('directory')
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
      await api.post('/servers/import/directory', {
        ...form, port: form.port ? Number(form.port) : undefined,
      })
      toast.success('サーバーをインポートしました！')
      onImported(); onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'インポートに失敗しました')
    } finally { setLoading(false) }
  }

  const submitZip = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!zipFile) { toast.error('ZIPファイルを選択してください'); return }
    setLoading(true)
    try {
      const fd = new FormData()
      fd.append('file', zipFile)
      Object.entries(form).forEach(([k, v]) => { if (v) fd.append(k, String(v)) })
      await api.post('/servers/import/zip', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      toast.success('ZIPからインポートしました！')
      onImported(); onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'インポートに失敗しました')
    } finally { setLoading(false) }
  }

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] overflow-y-auto">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-2">📦 サーバーをインポート</h2>
        <p className="text-sm text-gray-400 mb-5">既存のサーバーデータを管理下に登録します</p>

        {/* タブ */}
        <div className="flex gap-2 mb-5 p-1 bg-pastel-blue/10 rounded-2xl">
          {(['directory', 'zip'] as const).map(m => (
            <button key={m} onClick={() => setMode(m)}
              className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-xl font-bold text-sm transition-all ${mode === m ? 'bg-white dark:bg-dream-surface shadow-btn text-gray-700 dark:text-white' : 'text-gray-400 hover:text-gray-600'}`}>
              {m === 'directory' ? <><FolderOpen size={14} /> ディレクトリ指定</> : <><Upload size={14} /> ZIPアップロード</>}
            </button>
          ))}
        </div>

        <form onSubmit={mode === 'directory' ? submitDirectory : submitZip} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">サーバー名 *</label>
              <input required value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} placeholder="my-server" className={INPUT_CLS} />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">表示名</label>
              <input value={form.display_name} onChange={e => setForm(f => ({ ...f, display_name: e.target.value }))} placeholder="My Server" className={INPUT_CLS} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">種別</label>
              <select value={form.server_type} onChange={e => setForm(f => ({ ...f, server_type: e.target.value }))} className={INPUT_CLS}>
                {SERVER_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">MCバージョン</label>
              <input value={form.mc_version} onChange={e => setForm(f => ({ ...f, mc_version: e.target.value }))} placeholder="1.21.4" className={INPUT_CLS} />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="text-xs font-bold text-gray-500 mb-1 block">最大メモリ</label><input value={form.max_memory} onChange={e => setForm(f => ({ ...f, max_memory: e.target.value }))} placeholder="2G" className={INPUT_CLS} /></div>
            <div><label className="text-xs font-bold text-gray-500 mb-1 block">最小メモリ</label><input value={form.min_memory} onChange={e => setForm(f => ({ ...f, min_memory: e.target.value }))} placeholder="1G" className={INPUT_CLS} /></div>
            <div><label className="text-xs font-bold text-gray-500 mb-1 block">ポート</label><input type="number" value={form.port} onChange={e => setForm(f => ({ ...f, port: e.target.value }))} placeholder="自動" className={INPUT_CLS} /></div>
          </div>

          {mode === 'directory' ? (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">ディレクトリ（絶対パス） *</label>
              <input required value={form.directory} onChange={e => setForm(f => ({ ...f, directory: e.target.value }))} placeholder="/home/user/servers/my-server" className={INPUT_CLS + ' font-mono'} />
              <p className="text-xs text-gray-400 mt-1">サーバーファイルが入っているディレクトリの絶対パスを入力してください</p>
            </div>
          ) : (
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">サーバー ZIP ファイル *</label>
              <label className={`flex items-center gap-3 cursor-pointer px-4 py-3 rounded-xl border-2 ${zipFile ? 'border-pastel-blue bg-pastel-blue/10' : 'border-dashed border-gray-300 dark:border-dream-border hover:border-pastel-blue'} transition-colors`}>
                <Upload size={17} className={zipFile ? 'text-blue-500' : 'text-gray-400'} />
                <span className={`text-sm font-semibold ${zipFile ? 'text-blue-600 dark:text-blue-400' : 'text-gray-400'}`}>
                  {zipFile ? zipFile.name : 'クリックして ZIP を選択...'}
                </span>
                <input type="file" accept=".zip" className="hidden" onChange={e => setZipFile(e.target.files?.[0] || null)} />
              </label>
            </div>
          )}

          <motion.button type="submit" disabled={loading} whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-70 flex items-center justify-center gap-2">
            <HardDriveDownload size={17} />
            {loading ? 'インポート中...' : 'インポートする'}
          </motion.button>
        </form>
      </motion.div>
    </motion.div>
  )
}

// ──────────────────────────
// メインページ
// ──────────────────────────
export default function ServersPage() {
  const [servers,      setServers]      = useState<MinecraftServer[]>([])
  const [showCreate,   setShowCreate]   = useState(false)
  const [showImport,   setShowImport]   = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<MinecraftServer | null>(null)
  const [loading,      setLoading]      = useState(true)

  const load = useCallback(async () => {
    try {
      const res = await serverApi.list()
      setServers(res.data)
    } catch {} finally { setLoading(false) }
  }, [])

  useEffect(() => {
    load()
    const t = setInterval(load, 8000)
    return () => clearInterval(t)
  }, [load])

  const ghostCount = servers.filter(s => (s as any).status === 'lost').length

  return (
    <AppLayout title="サーバー管理">
      <div className="space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-3">
            <p className="text-sm text-gray-500 font-semibold">{servers.length} 件のサーバー</p>
            {ghostCount > 0 && (
              <span className="flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full bg-orange-100 text-orange-600">
                <AlertTriangle size={12} /> {ghostCount} 件のゴーストサーバー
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
              <HardDriveDownload size={15} /> インポート
            </motion.button>
            <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)}
              className="flex items-center gap-2 px-4 py-2.5 btn-puffy text-gray-700 font-bold text-sm">
              <Plus size={16} /> サーバーを追加
            </motion.button>
          </div>
        </div>

        {loading ? (
          <div className="text-center py-20 text-gray-400">読み込み中...</div>
        ) : servers.length === 0 ? (
          <div className="card-puffy p-16 text-center">
            <div className="text-6xl mb-4">🌿</div>
            <h3 className="text-xl font-black text-gray-700 dark:text-white mb-2">まだサーバーがありません</h3>
            <p className="text-gray-400 mb-6">右上の「サーバーを追加」から始めましょう</p>
            <div className="flex gap-3 justify-center flex-wrap">
              <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowCreate(true)} className="btn-puffy px-8 py-3 font-black text-gray-700">
                ＋ 最初のサーバーを追加
              </motion.button>
              <motion.button whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }} onClick={() => setShowImport(true)}
                className="px-8 py-3 rounded-2xl border-2 border-pastel-blue/40 font-black text-gray-600 dark:text-gray-300 hover:bg-pastel-blue/10 transition-colors">
                📦 既存をインポート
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
        {showCreate  && <CreateModal onClose={() => setShowCreate(false)} onCreated={load} />}
        {showImport  && <ImportModal onClose={() => setShowImport(false)} onImported={load} />}
        {deleteTarget && <DeleteModal server={deleteTarget} onClose={() => setDeleteTarget(null)} onDeleted={load} />}
      </AnimatePresence>
    </AppLayout>
  )
}
