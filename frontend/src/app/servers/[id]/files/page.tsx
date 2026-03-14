'use client'
import { useEffect, useState, useCallback } from 'react'
import { useParams } from 'next/navigation'
import AppLayout from '@/components/layout/AppLayout'
import { fileApi } from '@/lib/api'
import { FileItem } from '@/types'
import { Folder, FileText, Upload, Trash2, Edit3, ArrowLeft, Plus, Download } from 'lucide-react'
import { formatBytes } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion } from 'framer-motion'

export default function FilesPage() {
  const params = useParams()
  const serverId = params.id as string
  const [items, setItems] = useState<FileItem[]>([])
  const [currentPath, setCurrentPath] = useState('')
  const [editingFile, setEditingFile] = useState<string | null>(null)
  const [fileContent, setFileContent] = useState('')
  const [loading, setLoading] = useState(true)

  const loadDir = useCallback(async (path = currentPath) => {
    setLoading(true)
    try {
      const res = await fileApi.list(serverId, path)
      setItems(res.data.items)
    } catch {
      toast.error('ファイル一覧の取得に失敗しました')
    } finally {
      setLoading(false)
    }
  }, [serverId, currentPath])

  useEffect(() => { loadDir(currentPath) }, [currentPath])

  const navigate = (item: FileItem) => {
    if (item.is_dir) setCurrentPath(item.path)
    else openFile(item.path)
  }

  const openFile = async (path: string) => {
    try {
      const res = await fileApi.read(serverId, path)
      setFileContent(res.data.content)
      setEditingFile(path)
    } catch {
      toast.error('ファイルを開けませんでした')
    }
  }

  const saveFile = async () => {
    if (!editingFile) return
    try {
      await fileApi.write(serverId, editingFile, fileContent)
      toast.success('保存しました')
    } catch {
      toast.error('保存に失敗しました')
    }
  }

  const deleteItem = async (path: string) => {
    if (!confirm('削除しますか？')) return
    await fileApi.delete(serverId, path)
    loadDir()
    toast.success('削除しました')
  }

  const upload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    await fileApi.upload(serverId, file, currentPath)
    toast.success('アップロードしました')
    loadDir()
  }

  const goUp = () => {
    const parts = currentPath.split('/')
    parts.pop()
    setCurrentPath(parts.join('/'))
  }

  return (
    <AppLayout title="ファイルマネージャー">
      {editingFile ? (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <button onClick={() => setEditingFile(null)} className="p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
                <ArrowLeft size={18} />
              </button>
              <span className="font-mono text-sm text-gray-600 dark:text-gray-300">{editingFile}</span>
            </div>
            <button onClick={saveFile} className="btn-puffy px-4 py-2 text-gray-700 font-bold text-sm">💾 保存</button>
          </div>
          <div className="card-puffy p-0 overflow-hidden">
            <textarea
              value={fileContent}
              onChange={e => setFileContent(e.target.value)}
              className="w-full h-[600px] p-4 font-mono text-sm bg-gray-950 text-green-300 focus:outline-none rounded-3xl resize-none"
            />
          </div>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm">
              <button onClick={() => setCurrentPath('')} className="font-bold text-blue-500 hover:underline">ルート</button>
              {currentPath.split('/').filter(Boolean).map((part, i, arr) => (
                <span key={i} className="flex items-center gap-1">
                  <span className="text-gray-400">/</span>
                  <button
                    onClick={() => setCurrentPath(arr.slice(0, i + 1).join('/'))}
                    className="font-semibold text-blue-400 hover:underline"
                  >{part}</button>
                </span>
              ))}
            </div>
            <div className="flex gap-2">
              {currentPath && (
                <button onClick={goUp} className="p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
                  <ArrowLeft size={16} className="text-gray-500" />
                </button>
              )}
              <label className="btn-puffy px-3 py-2 text-gray-700 font-bold text-sm cursor-pointer flex items-center gap-1">
                <Upload size={14} /> アップロード
                <input type="file" className="hidden" onChange={upload} />
              </label>
            </div>
          </div>

          <div className="card-puffy p-4">
            {loading ? (
              <div className="text-center py-10 text-gray-400">読み込み中...</div>
            ) : items.length === 0 ? (
              <div className="text-center py-10 text-gray-400">空のディレクトリです</div>
            ) : (
              <div className="space-y-1">
                {items.map((item) => (
                  <motion.div
                    key={item.path}
                    whileHover={{ x: 2 }}
                    className="flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-pastel-blue/10 dark:hover:bg-dream-surface cursor-pointer group"
                    onClick={() => navigate(item)}
                  >
                    {item.is_dir
                      ? <Folder size={18} className="text-yellow-400 flex-shrink-0" />
                      : <FileText size={18} className="text-gray-400 flex-shrink-0" />
                    }
                    <span className="flex-1 font-semibold text-gray-700 dark:text-white text-sm">{item.name}</span>
                    {!item.is_dir && (
                      <span className="text-xs text-gray-400">{formatBytes(item.size)}</span>
                    )}
                    <div className="opacity-0 group-hover:opacity-100 flex gap-1" onClick={e => e.stopPropagation()}>
                      {!item.is_dir && (
                        <a
                          href={fileApi.downloadUrl(serverId, item.path)}
                          className="p-1.5 rounded-lg hover:bg-blue-100 text-blue-500"
                          title="ダウンロード"
                        >
                          <Download size={14} />
                        </a>
                      )}
                      <button
                        onClick={() => deleteItem(item.path)}
                        className="p-1.5 rounded-lg hover:bg-red-100 text-red-400"
                        title="削除"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </motion.div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </AppLayout>
  )
}
