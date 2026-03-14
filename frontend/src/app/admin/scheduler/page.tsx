'use client'
import { useEffect, useState } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { schedulerApi, serverApi } from '@/lib/api'
import { Plus, Trash2, ToggleLeft, ToggleRight, X } from 'lucide-react'
import { formatDate } from '@/lib/utils'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'

function CreateTaskModal({ onClose, onCreated, servers }: any) {
  const [form, setForm] = useState({
    name: '', task_type: 'backup', cron_expression: '0 3 * * *',
    server_id: '', payload: '{}', is_enabled: true,
  })
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await schedulerApi.create({ ...form, server_id: form.server_id || null })
      toast.success('タスクを作成しました'); onCreated(); onClose()
    } catch { toast.error('エラーが発生しました') }
  }
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9 }} animate={{ scale: 1 }} className="card-puffy w-full max-w-md p-8 relative">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100"><X size={18} /></button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-5">📅 タスクを追加</h2>
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">タスク名 *</label>
            <input required value={form.name} onChange={e => setForm({ ...form, name: e.target.value })}
              className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-gray-500 mb-1">種別</label>
              <select value={form.task_type} onChange={e => setForm({ ...form, task_type: e.target.value })}
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none">
                <option value="backup">バックアップ</option>
                <option value="restart">再起動</option>
                <option value="command">コマンド</option>
                <option value="broadcast">ブロードキャスト</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-gray-500 mb-1">サーバー</label>
              <select value={form.server_id} onChange={e => setForm({ ...form, server_id: e.target.value })}
                className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-semibold focus:outline-none">
                <option value="">全サーバー</option>
                {servers.map((s: any) => <option key={s.id} value={s.id}>{s.display_name || s.name}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-bold text-gray-500 mb-1">Cron式</label>
            <input value={form.cron_expression} onChange={e => setForm({ ...form, cron_expression: e.target.value })}
              placeholder="0 3 * * *"
              className="w-full px-3 py-2.5 rounded-xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-mono font-semibold focus:outline-none" />
            <p className="text-xs text-gray-400 mt-1">例: 0 3 * * * (毎日3時)</p>
          </div>
          <button type="submit" className="w-full btn-puffy py-3 text-gray-700 font-black">作成</button>
        </form>
      </motion.div>
    </motion.div>
  )
}

export default function SchedulerPage() {
  const [tasks, setTasks] = useState<any[]>([])
  const [servers, setServers] = useState<any[]>([])
  const [showCreate, setShowCreate] = useState(false)

  const load = () => {
    schedulerApi.list().then(r => setTasks(r.data)).catch(() => {})
    serverApi.list().then(r => setServers(r.data)).catch(() => {})
  }
  useEffect(load, [])

  const toggle = async (id: string) => {
    await schedulerApi.toggle(id); load()
  }
  const del = async (id: string) => {
    if (!confirm('削除しますか？')) return
    await schedulerApi.delete(id); toast.success('削除しました'); load()
  }

  const TASK_LABELS: Record<string, string> = { backup: '💾 バックアップ', restart: '🔄 再起動', command: '⌨️ コマンド', broadcast: '📢 ブロードキャスト' }

  return (
    <AppLayout title="タスクスケジューラ">
      <div className="space-y-4">
        <div className="flex justify-end">
          <button onClick={() => setShowCreate(true)} className="btn-puffy px-4 py-2.5 text-gray-700 font-bold text-sm flex items-center gap-2">
            <Plus size={14} /> タスクを追加
          </button>
        </div>
        <div className="card-puffy p-4 space-y-2">
          {tasks.length === 0 ? (
            <div className="text-center py-10 text-gray-400">スケジュールされたタスクがありません</div>
          ) : tasks.map(t => (
            <div key={t.id} className="flex items-center justify-between p-4 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-gray-700 dark:text-white">{t.name}</span>
                  <span className="text-xs font-bold px-2 py-0.5 bg-white dark:bg-dream-bg rounded-lg text-gray-500">{TASK_LABELS[t.task_type] || t.task_type}</span>
                </div>
                <p className="text-xs text-gray-400 font-mono mt-1">{t.cron_expression}</p>
                {t.last_run && <p className="text-xs text-gray-400">最終実行: {formatDate(t.last_run)}</p>}
              </div>
              <div className="flex items-center gap-2">
                <button onClick={() => toggle(t.id)} className={t.is_enabled ? 'text-green-500' : 'text-gray-400'}>
                  {t.is_enabled ? <ToggleRight size={28} /> : <ToggleLeft size={28} />}
                </button>
                <button onClick={() => del(t.id)} className="p-2 rounded-xl hover:bg-red-100 text-red-400"><Trash2 size={15} /></button>
              </div>
            </div>
          ))}
        </div>
      </div>
      <AnimatePresence>
        {showCreate && <CreateTaskModal onClose={() => setShowCreate(false)} onCreated={load} servers={servers} />}
      </AnimatePresence>
    </AppLayout>
  )
}
