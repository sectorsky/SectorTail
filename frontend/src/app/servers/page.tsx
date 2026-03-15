'use client'
import { useEffect, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import ServerCard from '@/components/server/ServerCard'
import { serverApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import { Plus, RefreshCw, X, Trash2, AlertTriangle } from 'lucide-react'
import toast from 'react-hot-toast'

const SERVER_TYPES = ['vanilla', 'paper', 'spigot', 'forge', 'fabric', 'bedrock']

// ─────────────────────────────────────────────────────────────
// 機能①: 削除確認モーダル
// ─────────────────────────────────────────────────────────────
function DeleteModal({
  server,
  onClose,
  onDeleted,
}: {
  server: MinecraftServer
  onClose: () => void
  onDeleted: () => void
}) {
  const [deleteFiles, setDeleteFiles] = useState(false)
  const [loading, setLoading] = useState(false)

  const handleDelete = async () => {
    setLoading(true)
    try {
      await serverApi.delete(server.id, deleteFiles)
      toast.success(`「${server.display_name || server.name}」を削除しました`)
      onDeleted()
      onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || '削除に失敗しました')
    } finally {
      setLoading(false)
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-md p-8 relative"
      >
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
          <X size={18} />
        </button>
        <div className="flex items-center gap-3 mb-4">
          <div className="w-12 h-12 bg-red-100 rounded-2xl flex items-center justify-center">
            <AlertTriangle size={24} className="text-red-500" />
          </div>
          <div>
            <h2 className="text-xl font-black text-gray-800 dark:text-white">サーバーを削除</h2>
            <p className="text-sm text-gray-400">{server.display_name || server.name}</p>
          </div>
        </div>

        <p className="text-sm text-gray-600 dark:text-gray-300 mb-4">
          この操作は取り消せません。本当に削除しますか？
        </p>

        <label className="flex items-start gap-3 p-3 rounded-xl border-2 border-red-200 dark:border-red-900/40 bg-red-50 dark:bg-red-900/10 cursor-pointer mb-6">
          <input
            type="checkbox"
            checked={deleteFiles}
            onChange={e => setDeleteFiles(e.target.checked)}
            className="mt-0.5 w-4 h-4 rounded accent-red-500"
          />
          <div>
            <p className="text-sm font-bold text-red-600">サーバーファイルも完全削除する</p>
            <p className="text-xs text-red-400 mt-0.5">
              ワールドデータ・設定ファイルをすべて削除します（復元不可）
            </p>
          </div>
        </label>

        <div className="flex gap-3">
          <button
            onClick={onClose}
            className="flex-1 py-2.5 rounded-2xl border-2 border-gray-200 dark:border-dream-border font-bold text-gray-500 hover:bg-gray-50 dark:hover:bg-dream-surface transition-colors"
          >
            キャンセル
          </button>
          <motion.button
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            onClick={handleDelete}
            disabled={loading}
            className="flex-1 py-2.5 rounded-2xl bg-red-500 text-white font-bold shadow-btn disabled:opacity-50 flex items-center justify-center gap-2"
          >
            <Trash2 size={15} />
            {loading ? '削除中...' : '削除する'}
          </motion.button>
        </div>
      </motion.div>
    </motion.div>
  )
}

// ─────────────────────────────────────────────────────────────
// 機能③: サーバー作成モーダル（動的バージョン一覧）
// ─────────────────────────────────────────────────────────────
function CreateModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    name: '', display_name: '', server_type: 'vanilla',
    mc_version: '', max_memory: '2G', min_memory: '1G',
    port: '', motd: 'A Minecraft Server powered by Sector-Tail',
    auto_restart: false,
  })
  const [loading, setLoading] = useState(false)
  // 機能③: 動的バージョン一覧
  const [mcVersions, setMcVersions] = useState<string[]>([])
  const [versionsLoading, setVersionsLoading] = useState(true)

  useEffect(() => {
    serverApi.getMcVersions()
      .then(res => {
        const { versions, latest } = res.data
        setMcVersions(versions)
        setForm(f => ({ ...f, mc_version: latest || versions[0] || '1.21.4' }))
      })
      .catch(() => {
        // フォールバック
        const fallback = ['1.21.4', '1.21.1', '1.20.4', '1.20.1', '1.19.4', '1.18.2']
        setMcVersions(fallback)
        setForm(f => ({ ...f, mc_version: fallback[0] }))
      })
      .finally(() => setVersionsLoading(false))
  }, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    try {
      await serverApi.create({ ...form, port: form.port ? Number(form.port) : undefined })
      toast.success('サーバーを追加しました！🎉')
      onCreated()
      onClose()
    } catch (e: any) {
      toast.error(e.response?.data?.detail || 'エラーが発生しました')
    } finally {
      setLoading(false)
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}
    >
      <motion.div
        initial={{ scale: 0.9, y: 20 }}
        animate={{ scale: 1, y: 0 }}
        exit={{ scale: 0.9, y: 20 }}
        className="card-puffy w-full max-w-lg p-8 relative max-h-[90vh] overflow-y-auto"
      >
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
          <X size={18} />
        </button>
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-6">➕ サーバーを追加</h2>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">サーバー名 *</label>
              <input
                required
                value={form.name}
                onChange={e => setForm({ ...form, name: e.target.value })}
                placeholder="my-server"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue"
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">表示名</label>
              <input
                value={form.display_name}
                onChange={e => setForm({ ...form, display_name: e.target.value })}
                placeholder="My Server"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">種別</label>
              <select
                value={form.server_type}
                onChange={e => setForm({ ...form, server_type: e.target.value })}
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none"
              >
                {SERVER_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              {/* 機能③: 動的バージョンドロップダウン（手入力も可能） */}
              <label className="text-xs font-bold text-gray-500 mb-1 block">
                MCバージョン
                {versionsLoading && <span className="ml-1 text-gray-300">取得中...</span>}
              </label>
              {mcVersions.length > 0 ? (
                <select
                  value={form.mc_version}
                  onChange={e => setForm({ ...form, mc_version: e.target.value })}
                  className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none"
                >
                  {mcVersions.map(v => (
                    <option key={v} value={v}>{v}</option>
                  ))}
                </select>
              ) : (
                <input
                  value={form.mc_version}
                  onChange={e => setForm({ ...form, mc_version: e.target.value })}
                  placeholder="1.21.4"
                  className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue"
                />
              )}
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">最大メモリ</label>
              <input
                value={form.max_memory}
                onChange={e => setForm({ ...form, max_memory: e.target.value })}
                placeholder="2G"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue"
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">最小メモリ</label>
              <input
                value={form.min_memory}
                onChange={e => setForm({ ...form, min_memory: e.target.value })}
                placeholder="1G"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue"
              />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">ポート</label>
              <input
                type="number"
                value={form.port}
                onChange={e => setForm({ ...form, port: e.target.value })}
                placeholder="自動"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue"
              />
            </div>
          </div>

          <div className="flex items-center gap-3">
            <input
              type="checkbox"
              id="auto_restart"
              checked={form.auto_restart}
              onChange={e => setForm({ ...form, auto_restart: e.target.checked })}
              className="w-4 h-4 rounded"
            />
            <label htmlFor="auto_restart" className="text-sm font-semibold text-gray-600 dark:text-gray-300">
              クラッシュ時に自動再起動
            </label>
          </div>

          <motion.button
            type="submit"
            disabled={loading || versionsLoading}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-70"
          >
            {loading ? '作成中...' : '🚀 サーバーを作成'}
          </motion.button>
        </form>
      </motion.div>
    </motion.div>
  )
}

// ─────────────────────────────────────────────────────────────
// メインページ
// ─────────────────────────────────────────────────────────────
export default function ServersPage() {
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<MinecraftServer | null>(null)
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    try {
      const res = await serverApi.list()
      setServers(res.data)
    } catch {} finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    load()
    const t = setInterval(load, 8000)
    return () => clearInterval(t)
  }, [load])

  // 機能②: ゴーストサーバー（status === 'lost'）の件数
  const ghostCount = servers.filter(s => (s as any).status === 'lost').length

  return (
    <AppLayout title="サーバー管理">
      <div className="space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-3">
            <p className="text-sm text-gray-500 font-semibold">{servers.length} 件のサーバー</p>
            {/* 機能②: ゴースト警告バナー */}
            {ghostCount > 0 && (
              <span className="flex items-center gap-1.5 text-xs font-bold px-3 py-1 rounded-full bg-orange-100 text-orange-600">
                <AlertTriangle size={12} />
                {ghostCount} 件のゴーストサーバー
              </span>
            )}
          </div>
          <div className="flex gap-2">
            <motion.button
              whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
              onClick={load}
              className="p-2.5 rounded-xl bg-white dark:bg-dream-surface border border-pastel-blue/30 shadow-sm"
            >
              <RefreshCw size={16} className="text-gray-500" />
            </motion.button>
            <motion.button
              whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
              onClick={() => setShowCreate(true)}
              className="flex items-center gap-2 px-4 py-2.5 btn-puffy text-gray-700 font-bold text-sm"
            >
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
            <motion.button
              whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}
              onClick={() => setShowCreate(true)}
              className="btn-puffy px-8 py-3 font-black text-gray-700"
            >
              ＋ 最初のサーバーを追加
            </motion.button>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
            <AnimatePresence>
              {servers.map(s => (
                <ServerCard
                  key={s.id}
                  server={s}
                  onRefresh={load}
                  onDelete={() => setDeleteTarget(s)}
                />
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>

      <AnimatePresence>
        {showCreate && (
          <CreateModal onClose={() => setShowCreate(false)} onCreated={load} />
        )}
        {deleteTarget && (
          <DeleteModal
            server={deleteTarget}
            onClose={() => setDeleteTarget(null)}
            onDeleted={load}
          />
        )}
      </AnimatePresence>
    </AppLayout>
  )
}