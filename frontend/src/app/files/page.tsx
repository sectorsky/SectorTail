'use client'
// ②修正: 全体用ファイルマネージャー
// サイドバーから /files にアクセスすると、サーバー一覧が表示され
// 各サーバーのルートディレクトリをファイルマネージャーとして開ける
'use client'
import { useEffect, useState, useCallback, useRef } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { Suspense } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { fileApi, serverApi } from '@/lib/api'
import { FileItem } from '@/types'
import {
  Folder, FileText, Upload, Trash2, ArrowLeft,
  Download, RefreshCw, FolderPlus, Edit2, Server,
} from 'lucide-react'
import { formatBytes } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'

const EDITABLE_EXTS = new Set([
  'txt', 'json', 'yml', 'yaml', 'properties', 'cfg', 'conf',
  'xml', 'toml', 'ini', 'md', 'sh', 'bat', 'log', 'py', 'js', 'ts',
])
function isEditable(name: string) {
  return EDITABLE_EXTS.has(name.split('.').pop()?.toLowerCase() || '')
}

// ── ファイルマネージャー本体（サーバーID確定後） ─────────────────
function FileManagerPanel({ serverId, serverName }: { serverId: string; serverName: string }) {
  const [items, setItems]             = useState<FileItem[]>([])
  const [currentPath, setCurrentPath] = useState('')
  const [editingFile, setEditingFile] = useState<string | null>(null)
  const [fileContent, setFileContent] = useState('')
  const [loading, setLoading]         = useState(false)
  const [saving, setSaving]           = useState(false)
  const [newDirName, setNewDirName]   = useState('')
  const [showNewDir, setShowNewDir]   = useState(false)
  const isMounted = useRef(true)

  useEffect(() => {
    isMounted.current = true
    return () => { isMounted.current = false }
  }, [])

  const loadDir = useCallback(async (path?: string) => {
    const target = path !== undefined ? path : currentPath
    setLoading(true)
    try {
      const res = await fileApi.list(serverId, target)
      if (isMounted.current) setItems(res.data.items)
    } catch {
      if (isMounted.current) toast.error('ファイル一覧の取得に失敗しました')
    } finally {
      if (isMounted.current) setLoading(false)
    }
  }, [serverId, currentPath])

  useEffect(() => { loadDir(currentPath) }, [currentPath, serverId])

  const openFile = async (path: string) => {
    setFileContent(''); setEditingFile(path)
    try {
      const res = await fileApi.read(serverId, path)
      if (isMounted.current) setFileContent(res.data.content)
    } catch {
      if (isMounted.current) { toast.error('ファイルを開けませんでした'); setEditingFile(null) }
    }
  }

  const saveFile = async () => {
    if (!editingFile || saving) return
    setSaving(true)
    try {
      await fileApi.write(serverId, editingFile, fileContent)
      if (isMounted.current) toast.success('保存しました')
    } catch {
      if (isMounted.current) toast.error('保存に失敗しました')
    } finally {
      if (isMounted.current) setSaving(false)
    }
  }

  const deleteItem = async (e: React.MouseEvent, path: string) => {
    e.stopPropagation()
    if (!confirm('削除しますか？')) return
    try {
      await fileApi.delete(serverId, path)
      if (isMounted.current) { toast.success('削除しました'); loadDir() }
    } catch {
      if (isMounted.current) toast.error('削除に失敗しました')
    }
  }

  const upload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]; if (!file) return
    e.target.value = ''
    const tid = toast.loading(`${file.name} をアップロード中...`)
    try {
      await fileApi.upload(serverId, file, currentPath)
      if (isMounted.current) { toast.success('アップロードしました', { id: tid }); loadDir() }
    } catch {
      if (isMounted.current) toast.error('アップロードに失敗しました', { id: tid })
    }
  }

  const createDir = async () => {
    if (!newDirName.trim()) return
    try {
      const p = currentPath ? `${currentPath}/${newDirName}` : newDirName
      await fileApi.mkdir(serverId, p)
      if (isMounted.current) { toast.success('フォルダを作成しました'); setNewDirName(''); setShowNewDir(false); loadDir() }
    } catch {
      if (isMounted.current) toast.error('フォルダの作成に失敗しました')
    }
  }

  const breadcrumbs = currentPath.split('/').filter(Boolean)

  return (
    <AnimatePresence mode="wait">
      {editingFile ? (
        <motion.div key="editor" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="space-y-4">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center gap-3">
              <button onClick={() => { setEditingFile(null); setFileContent('') }} className="p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
                <ArrowLeft size={18} />
              </button>
              <span className="font-mono text-sm text-gray-600 dark:text-gray-300 truncate max-w-xs lg:max-w-md">{editingFile}</span>
            </div>
            <button onClick={saveFile} disabled={saving} className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm disabled:opacity-50">
              {saving ? '保存中...' : '💾 保存'}
            </button>
          </div>
          <div className="card-puffy p-0 overflow-hidden">
            <textarea value={fileContent} onChange={e => setFileContent(e.target.value)}
              className="w-full h-[60vh] p-4 font-mono text-sm bg-gray-950 text-green-300 focus:outline-none rounded-3xl resize-none" spellCheck={false} />
          </div>
        </motion.div>
      ) : (
        <motion.div key="list" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="space-y-4">
          {/* ツールバー */}
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center gap-1 text-sm flex-wrap">
              <span className="font-bold text-gray-500 flex items-center gap-1"><Server size={14} />{serverName}</span>
              <span className="text-gray-400">/</span>
              <button onClick={() => setCurrentPath('')} className="font-bold text-blue-500 hover:underline">ルート</button>
              {breadcrumbs.map((p, i) => (
                <span key={i} className="flex items-center gap-1">
                  <span className="text-gray-400">/</span>
                  <button onClick={() => setCurrentPath(breadcrumbs.slice(0, i + 1).join('/'))} className="font-semibold text-blue-400 hover:underline">{p}</button>
                </span>
              ))}
            </div>
            <div className="flex gap-2 flex-wrap">
              {currentPath && <button onClick={() => setCurrentPath(breadcrumbs.slice(0, -1).join('/'))} className="p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface" title="上へ"><ArrowLeft size={16} className="text-gray-500" /></button>}
              <button onClick={() => loadDir()} disabled={loading} className="p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface disabled:opacity-50" title="更新"><RefreshCw size={16} className={`text-gray-500 ${loading ? 'animate-spin' : ''}`} /></button>
              <button onClick={() => setShowNewDir(v => !v)} className="p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface" title="新規フォルダ"><FolderPlus size={16} className="text-gray-500" /></button>
              <label className="btn-puffy px-3 py-2 text-gray-700 font-bold text-sm cursor-pointer flex items-center gap-1">
                <Upload size={14} /> アップロード
                <input type="file" className="hidden" onChange={upload} />
              </label>
            </div>
          </div>
          <AnimatePresence>
            {showNewDir && (
              <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} className="flex gap-2">
                <input value={newDirName} onChange={e => setNewDirName(e.target.value)} onKeyDown={e => e.key === 'Enter' && createDir()}
                  placeholder="フォルダ名" autoFocus className="flex-1 px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none bg-white" />
                <button onClick={createDir} className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm">作成</button>
                <button onClick={() => { setShowNewDir(false); setNewDirName('') }} className="px-4 py-2 rounded-2xl border-2 border-gray-200 text-gray-500 font-bold text-sm">キャンセル</button>
              </motion.div>
            )}
          </AnimatePresence>
          <div className="card-puffy p-4">
            {loading ? <div className="text-center py-10 text-gray-400">読み込み中...</div>
              : items.length === 0 ? <div className="text-center py-10 text-gray-400">空のディレクトリです</div>
              : (
                <div className="space-y-1">
                  {items.map(item => (
                    <motion.div key={item.path} whileHover={{ x: 2 }}
                      className="flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-pastel-blue/10 dark:hover:bg-dream-surface cursor-pointer group"
                      onClick={() => item.is_dir ? setCurrentPath(item.path) : (isEditable(item.name) ? openFile(item.path) : toast(`${item.name} はテキストファイルではありません`, { icon: '⚠️' }))}>
                      {item.is_dir ? <Folder size={18} className="text-yellow-400 flex-shrink-0" />
                        : <FileText size={18} className={`flex-shrink-0 ${isEditable(item.name) ? 'text-blue-400' : 'text-gray-400'}`} />}
                      <span className="flex-1 font-semibold text-gray-700 dark:text-white text-sm truncate">{item.name}</span>
                      {!item.is_dir && <span className="text-xs text-gray-400 flex-shrink-0">{formatBytes(item.size)}</span>}
                      <div className="opacity-0 group-hover:opacity-100 flex gap-1 flex-shrink-0">
                        {!item.is_dir && isEditable(item.name) && (
                          <button onClick={e => { e.stopPropagation(); openFile(item.path) }} className="p-1.5 rounded-lg hover:bg-blue-100 text-blue-400" title="編集"><Edit2 size={13} /></button>
                        )}
                        {!item.is_dir && (
                          <a href={fileApi.downloadUrl(serverId, item.path)} onClick={e => e.stopPropagation()} className="p-1.5 rounded-lg hover:bg-blue-100 text-blue-500" title="ダウンロード"><Download size={13} /></a>
                        )}
                        <button onClick={e => deleteItem(e, item.path)} className="p-1.5 rounded-lg hover:bg-red-100 text-red-400" title="削除"><Trash2 size={13} /></button>
                      </div>
                    </motion.div>
                  ))}
                </div>
              )}
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

// ── サーバー選択画面 ──────────────────────────────────────────────
function FilesPageInner() {
  const router       = useRouter()
  const searchParams = useSearchParams()
  const [servers, setServers]   = useState<any[]>([])
  const [loading, setLoading]   = useState(true)
  const [selectedId, setSelectedId] = useState<string | null>(searchParams.get('server'))
  const [selectedName, setSelectedName] = useState('')

  useEffect(() => {
    serverApi.list().then(res => {
      setServers(res.data)
      // URL で指定されていたサーバーの表示名を解決
      if (selectedId) {
        const s = res.data.find((x: any) => x.id === selectedId)
        if (s) setSelectedName(s.display_name || s.name)
      }
    }).catch(() => {}).finally(() => setLoading(false))
  }, [selectedId])

  const selectServer = (id: string, name: string) => {
    setSelectedId(id)
    setSelectedName(name)
    router.replace(`/files?server=${id}`, { scroll: false })
  }

  return (
    <AppLayout title="ファイル管理">
      {selectedId ? (
        <div className="space-y-4">
          {/* サーバー切り替えバー */}
          <div className="flex items-center gap-3 flex-wrap">
            <button
              onClick={() => { setSelectedId(null); router.replace('/files', { scroll: false }) }}
              className="flex items-center gap-1.5 px-3 py-2 rounded-2xl border-2 border-pastel-blue/40 text-gray-500 font-bold text-sm hover:bg-pastel-blue/10 transition-colors"
            >
              <ArrowLeft size={14} /> サーバー選択に戻る
            </button>
            <span className="text-sm font-black text-gray-700 dark:text-white flex items-center gap-2">
              <Server size={16} className="text-blue-400" /> {selectedName}
            </span>
          </div>
          <FileManagerPanel serverId={selectedId} serverName={selectedName} />
        </div>
      ) : (
        <div className="space-y-4">
          <p className="text-sm text-gray-500 font-semibold">
            ファイルを管理するサーバーを選択してください
          </p>
          {loading ? (
            <div className="text-center py-20 text-gray-400">読み込み中...</div>
          ) : servers.length === 0 ? (
            <div className="card-puffy p-16 text-center">
              <p className="text-gray-400">サーバーがありません</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {servers.map(s => (
                <motion.button
                  key={s.id}
                  whileHover={{ y: -3 }} whileTap={{ scale: 0.97 }}
                  onClick={() => selectServer(s.id, s.display_name || s.name)}
                  className="card-puffy p-5 text-left flex items-center gap-4 w-full"
                >
                  <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-pastel-blue to-pastel-pink flex items-center justify-center text-2xl shadow-btn flex-shrink-0">
                    {s.server_type === 'bedrock' ? '🪨' : s.server_type === 'paper' ? '📄' : '🌿'}
                  </div>
                  <div className="min-w-0">
                    <p className="font-black text-gray-800 dark:text-white truncate">{s.display_name || s.name}</p>
                    <p className="text-xs text-gray-400 mt-0.5">{s.mc_version} · :{s.port}</p>
                  </div>
                  <FolderOpen size={18} className="text-gray-300 ml-auto flex-shrink-0" />
                </motion.button>
              ))}
            </div>
          )}
        </div>
      )}
    </AppLayout>
  )
}

// FolderOpenアイコンのimport追加
import { FolderOpen } from 'lucide-react'

export default function FilesPage() {
  return (
    <Suspense>
      <FilesPageInner />
    </Suspense>
  )
}
