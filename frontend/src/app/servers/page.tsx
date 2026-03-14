'use client'
import { useEffect, useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import AppLayout from '@/components/layout/AppLayout'
import ServerCard from '@/components/server/ServerCard'
import { serverApi } from '@/lib/api'
import { MinecraftServer } from '@/types'
import { Plus, RefreshCw, X } from 'lucide-react'
import toast from 'react-hot-toast'

const SERVER_TYPES = ['vanilla', 'paper', 'spigot', 'forge', 'fabric', 'bedrock']

function CreateModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [form, setForm] = useState({
    name: '', display_name: '', server_type: 'vanilla',
    mc_version: '1.20.4', max_memory: '2G', min_memory: '1G',
    port: '', motd: 'A Minecraft Server powered by Sector-Tail',
    auto_restart: false,
  })
  const [loading, setLoading] = useState(false)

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
        className="card-puffy w-full max-w-lg p-8 relative"
      >
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface">
          <X size={18} />
        </button>
        <h2 className="text-2xl font-black text-gray-800 dark:text-white mb-6">➕ サーバーを追加</h2>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">サーバー名 *</label>
              <input required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })}
                placeholder="my-server"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue" />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">表示名</label>
              <input value={form.display_name} onChange={e => setForm({ ...form, display_name: e.target.value })}
                placeholder="My Server"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">種別</label>
              <select value={form.server_type} onChange={e => setForm({ ...form, server_type: e.target.value })}
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none">
                {SERVER_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">MCバージョン</label>
              <input value={form.mc_version} onChange={e => setForm({ ...form, mc_version: e.target.value })}
                placeholder="1.20.4"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue" />
            </div>
          </div>
          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">最大メモリ</label>
              <input value={form.max_memory} onChange={e => setForm({ ...form, max_memory: e.target.value })}
                placeholder="2G"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue" />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">最小メモリ</label>
              <input value={form.min_memory} onChange={e => setForm({ ...form, min_memory: e.target.value })}
                placeholder="1G"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue" />
            </div>
            <div>
              <label className="text-xs font-bold text-gray-500 mb-1 block">ポート</label>
              <input type="number" value={form.port} onChange={e => setForm({ ...form, port: e.target.value })}
                placeholder="自動"
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none focus:border-pastel-blue" />
            </div>
          </div>
          <div className="flex items-center gap-3">
            <input type="checkbox" id="auto_restart" checked={form.auto_restart}
              onChange={e => setForm({ ...form, auto_restart: e.target.checked })}
              className="w-4 h-4 rounded" />
            <label htmlFor="auto_restart" className="text-sm font-semibold text-gray-600 dark:text-gray-300">
              クラッシュ時に自動再起動
            </label>
          </div>
          <motion.button
            type="submit" disabled={loading}
            whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}
            className="w-full btn-puffy py-3 font-black text-gray-700 disabled:opacity-70"
          >
            {loading ? '作成中...' : '🚀 サーバーを作成'}
          </motion.button>
        </form>
      </motion.div>
    </motion.div>
  )
}

export default function ServersPage() {
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [showCreate, setShowCreate] = useState(false)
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

  return (
    <AppLayout title="サーバー管理">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <p className="text-sm text-gray-500 font-semibold">{servers.length} 件のサーバー</p>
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
                <ServerCard key={s.id} server={s} onRefresh={load} />
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>

      <AnimatePresence>
        {showCreate && <CreateModal onClose={() => setShowCreate(false)} onCreated={load} />}
      </AnimatePresence>
    </AppLayout>
  )
}
