'use client'
import { useState, useEffect, useCallback } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { Search, Download, Package, ExternalLink, Loader } from 'lucide-react'
import toast from 'react-hot-toast'
import { serverApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import axios from 'axios'
import Cookies from 'js-cookie'
import { motion, AnimatePresence } from 'framer-motion'

function getApiBase() {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL
  if (typeof window === 'undefined') return 'http://localhost:11443'
  return `${window.location.protocol}//${window.location.hostname}:11443`
}

const api = axios.create({ baseURL: `${getApiBase()}/api`, timeout: 30000 })
api.interceptors.request.use(cfg => {
  const t = Cookies.get('token'); if (t) cfg.headers.Authorization = `Bearer ${t}`; return cfg
})

interface ModHit {
  id: string
  slug?: string
  title?: string
  name?: string
  description?: string
  summary?: string
  author: string
  downloads: number
  icon_url?: string
  versions?: string[]
  source: 'modrinth' | 'curseforge'
}

interface ModVersion {
  id: string
  name: string
  version_number?: string
  display_name?: string
  game_versions?: string[]
  loaders?: string[]
  files?: Array<{ filename: string; url: string; size: number; primary: boolean }>
  download_url?: string
  file_name?: string
  date_published?: string
  date?: string
}

const SOURCE_TABS = [
  { key: 'modrinth', label: '🌿 Modrinth' },
  { key: 'curseforge', label: '🔥 CurseForge' },
]

const TYPE_OPTIONS = [
  { value: 'mod', label: 'Mod' },
  { value: 'plugin', label: 'Plugin' },
  { value: 'resourcepack', label: 'リソースパック' },
  { value: 'modpack', label: 'Modpack' },
]

function formatNumber(n?: number) {
  if (!n) return '0'
  if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`
  return String(n)
}

export default function ModsPage() {
  const [source, setSource] = useState<'modrinth' | 'curseforge'>('modrinth')
  const [query, setQuery] = useState('')
  const [gameVersion, setGameVersion] = useState('')
  const [projectType, setProjectType] = useState('mod')
  const [hits, setHits] = useState<ModHit[]>([])
  const [searching, setSearching] = useState(false)
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [mcVersions, setMcVersions] = useState<string[]>([])

  // バージョン選択モーダル
  const [selectedMod, setSelectedMod] = useState<ModHit | null>(null)
  const [versions, setVersions] = useState<ModVersion[]>([])
  const [loadingVersions, setLoadingVersions] = useState(false)
  const [targetServerId, setTargetServerId] = useState('')
  const [installing, setInstalling] = useState<string | null>(null)

  const loadServers = useCallback(async () => {
    try {
      const [sr, vr] = await Promise.all([serverApi.list(), serverApi.getMcVersions()])
      setServers(sr.data)
      setMcVersions(vr.data.versions || [])
    } catch {}
  }, [])

  useEffect(() => { loadServers() }, [loadServers])

  const search = async (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    if (!query.trim()) return
    setSearching(true)
    setHits([])
    try {
      let res
      if (source === 'modrinth') {
        res = await api.get('/mods/modrinth/search', {
          params: { query, project_type: projectType, game_version: gameVersion, limit: 20 }
        })
      } else {
        res = await api.get('/mods/curseforge/search', {
          params: { query, game_version: gameVersion, limit: 20 }
        })
      }
      setHits(res.data.hits || [])
      if ((res.data.hits || []).length === 0) toast('検索結果がありません', { icon: '🔍' })
    } catch (err: any) {
      const msg = err?.response?.data?.detail || '検索に失敗しました'
      toast.error(msg)
    } finally {
      setSearching(false)
    }
  }

  const openVersions = async (mod: ModHit) => {
    setSelectedMod(mod)
    setVersions([])
    setLoadingVersions(true)
    try {
      let res
      if (source === 'modrinth') {
        res = await api.get(`/mods/modrinth/${mod.id}/versions`, {
          params: { game_version: gameVersion }
        })
        setVersions(res.data.versions || [])
      } else {
        res = await api.get(`/mods/curseforge/${mod.id}/files`, {
          params: { game_version: gameVersion }
        })
        setVersions(res.data.files || [])
      }
    } catch {
      toast.error('バージョン一覧の取得に失敗しました')
    } finally {
      setLoadingVersions(false)
    }
  }

  const install = async (version: ModVersion) => {
    if (!targetServerId) { toast.error('インストール先サーバーを選択してください'); return }
    let fileUrl = '', filename = ''

    if (source === 'modrinth') {
      const primaryFile = version.files?.find(f => f.primary) || version.files?.[0]
      if (!primaryFile) { toast.error('ファイルが見つかりません'); return }
      fileUrl = primaryFile.url
      filename = primaryFile.filename
    } else {
      if (!version.download_url) { toast.error('ダウンロードURLが見つかりません'); return }
      fileUrl = version.download_url
      filename = version.file_name || `mod_${version.id}.jar`
    }

    setInstalling(version.id)
    try {
      await api.post(`/mods/modrinth/${targetServerId}/install`, { file_url: fileUrl, filename })
      toast.success(`${filename} のインストールを開始しました`)
      setSelectedMod(null)
    } catch {
      toast.error('インストールに失敗しました')
    } finally {
      setInstalling(null)
    }
  }

  return (
    <AppLayout title="Mod / Plugin ダウンローダー">
      <div className="space-y-4">

        {/* ソースタブ */}
        <div className="flex gap-2">
          {SOURCE_TABS.map(tab => (
            <button
              key={tab.key}
              onClick={() => { setSource(tab.key as any); setHits([]) }}
              className={`px-5 py-2.5 rounded-2xl font-bold text-sm transition-all ${source === tab.key ? 'btn-puffy text-gray-700 shadow-puffy' : 'bg-gray-100 dark:bg-dream-surface text-gray-500 hover:bg-pastel-blue/20'}`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* 検索フォーム */}
        <form onSubmit={search} className="card-puffy p-4">
          <div className="flex flex-wrap gap-3">
            <div className="flex-1 min-w-48">
              <input
                value={query}
                onChange={e => setQuery(e.target.value)}
                placeholder="Mod/Plugin名を検索..."
                className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-semibold"
              />
            </div>
            {source === 'modrinth' && (
              <select
                value={projectType}
                onChange={e => setProjectType(e.target.value)}
                className="px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none bg-white"
              >
                {TYPE_OPTIONS.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
              </select>
            )}
            <select
              value={gameVersion}
              onChange={e => setGameVersion(e.target.value)}
              className="px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none bg-white"
            >
              <option value="">バージョン: すべて</option>
              {mcVersions.map(v => <option key={v} value={v}>{v}</option>)}
            </select>
            <button
              type="submit"
              disabled={searching}
              className="btn-puffy px-6 py-2.5 text-gray-700 font-bold flex items-center gap-2 disabled:opacity-50"
            >
              {searching ? <Loader size={16} className="animate-spin" /> : <Search size={16} />}
              検索
            </button>
          </div>
        </form>

        {/* 検索結果 */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {hits.map(hit => (
            <motion.div
              key={hit.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="card-puffy p-4 flex gap-3 hover:shadow-puffy-dark transition-shadow"
            >
              <div className="w-12 h-12 rounded-2xl overflow-hidden flex-shrink-0 bg-pastel-blue/20 flex items-center justify-center">
                {hit.icon_url ? (
                  <img src={hit.icon_url} alt={hit.title || hit.name} className="w-full h-full object-cover" />
                ) : (
                  <Package size={24} className="text-pastel-blue" />
                )}
              </div>
              <div className="flex-1 min-w-0">
                <h3 className="font-black text-gray-800 dark:text-white truncate text-sm">
                  {hit.title || hit.name}
                </h3>
                <p className="text-xs text-gray-500 mt-0.5 line-clamp-2">{hit.description || hit.summary}</p>
                <div className="flex items-center gap-3 mt-2 flex-wrap">
                  <span className="text-xs text-gray-400">by {hit.author}</span>
                  <span className="text-xs text-gray-400">⬇ {formatNumber(hit.downloads)}</span>
                </div>
              </div>
              <button
                onClick={() => openVersions(hit)}
                className="self-start p-2 rounded-xl bg-pastel-blue/20 hover:bg-pastel-blue/40 transition-colors flex-shrink-0"
                title="インストール"
              >
                <Download size={16} className="text-blue-600" />
              </button>
            </motion.div>
          ))}
        </div>

        {/* バージョン選択モーダル */}
        <AnimatePresence>
          {selectedMod && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4"
              onClick={e => e.target === e.currentTarget && setSelectedMod(null)}
            >
              <motion.div
                initial={{ scale: 0.9, y: 20 }}
                animate={{ scale: 1, y: 0 }}
                exit={{ scale: 0.9 }}
                className="card-puffy p-6 w-full max-w-lg max-h-[80vh] flex flex-col"
              >
                <div className="flex items-center gap-3 mb-4">
                  <Package size={20} className="text-pastel-blue" />
                  <h3 className="font-black text-gray-800 dark:text-white truncate">
                    {selectedMod.title || selectedMod.name}
                  </h3>
                </div>

                <div className="mb-4">
                  <label className="block text-sm font-bold text-gray-700 dark:text-white mb-2">インストール先サーバー</label>
                  <select
                    value={targetServerId}
                    onChange={e => setTargetServerId(e.target.value)}
                    className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none bg-white"
                  >
                    <option value="">サーバーを選択</option>
                    {servers.map(s => (
                      <option key={s.id} value={s.id}>{s.display_name || s.name}</option>
                    ))}
                  </select>
                </div>

                <div className="flex-1 overflow-y-auto space-y-2">
                  {loadingVersions ? (
                    <div className="text-center py-10 text-gray-400">バージョン一覧を取得中...</div>
                  ) : versions.length === 0 ? (
                    <div className="text-center py-10 text-gray-400">バージョンが見つかりません</div>
                  ) : (
                    versions.map(ver => (
                      <div key={ver.id} className="flex items-center justify-between p-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl gap-3">
                        <div className="min-w-0">
                          <p className="font-bold text-sm text-gray-800 dark:text-white truncate">
                            {ver.name || ver.display_name || ver.version_number}
                          </p>
                          {ver.game_versions && (
                            <p className="text-xs text-gray-400">{ver.game_versions.slice(0, 3).join(', ')}</p>
                          )}
                        </div>
                        <button
                          onClick={() => install(ver)}
                          disabled={installing === ver.id || !targetServerId}
                          className="btn-puffy px-3 py-1.5 text-gray-700 font-bold text-xs flex items-center gap-1 disabled:opacity-50 flex-shrink-0"
                        >
                          {installing === ver.id ? <Loader size={12} className="animate-spin" /> : <Download size={12} />}
                          インストール
                        </button>
                      </div>
                    ))
                  )}
                </div>

                <button
                  onClick={() => setSelectedMod(null)}
                  className="mt-4 w-full py-2.5 rounded-2xl border-2 border-gray-300 text-gray-600 font-bold hover:bg-gray-50"
                >
                  閉じる
                </button>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </AppLayout>
  )
}
