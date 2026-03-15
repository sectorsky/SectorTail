'use client'
import { useEffect, useState, useCallback } from 'react'
import AppLayout from '@/components/layout/AppLayout'
import { schedulerApi, serverApi } from '@/lib/api'
import { ScheduledTask, MinecraftServer } from '@/types'
import { Plus, Trash2, ToggleLeft, ToggleRight, Clock } from 'lucide-react'
import toast from 'react-hot-toast'
import { motion, AnimatePresence } from 'framer-motion'
import { format } from 'date-fns'
import { ja } from 'date-fns/locale'

const TASK_TYPES = [
  { value: 'backup', label: '💾 バックアップ' },
  { value: 'restart', label: '🔄 再起動' },
  { value: 'command', label: '⌨️ コマンド実行' },
  { value: 'broadcast', label: '📢 全サーバー一斉送信' },
]

const CRON_PRESETS = [
  { label: '毎日 午前3時', value: '0 3 * * *' },
  { label: '毎週月曜 午前3時', value: '0 3 * * 1' },
  { label: '6時間ごと', value: '0 */6 * * *' },
  { label: '毎時', value: '0 * * * *' },
  { label: '30分ごと', value: '*/30 * * * *' },
]

export default function SchedulerPage() {
  const [tasks, setTasks] = useState<ScheduledTask[]>([])
  const [servers, setServers] = useState<MinecraftServer[]>([])
  const [showCreate, setShowCreate] = useState(false)
  const [loading, setLoading] = useState(true)
  const [form, setForm] = useState({
    name: '',
    task_type: 'backup',
    server_id: '',
    cron_expression: '0 3 * * *',
    payload: '{}',
    is_enabled: true,
  })

  const load = useCallback(async () => {
    try {
      const [tr, sr] = await Promise.all([
        schedulerApi.list(),
        serverApi.list(),
      ])
      setTasks(tr.data)
      setServers(sr.data)
    } catch {
      toast.error('データの読み込みに失敗しました')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const create = async () => {
    if (!form.name.trim()) { toast.error('タスク名を入力してください'); return }
    if (!form.cron_expression.trim()) { toast.error('CRON式を入力してください'); return }
    try {
      // payloadのJSONバリデーション
      JSON.parse(form.payload || '{}')
    } catch {
      toast.error('ペイロードのJSON形式が不正です')
      return
    }
    try {
      await schedulerApi.create({
        ...form,
        server_id: form.server_id || null,
      })
      toast.success('タスクを作成しました')
      setShowCreate(false)
      setForm({ name: '', task_type: 'backup', server_id: '', cron_expression: '0 3 * * *', payload: '{}', is_enabled: true })
      load()
    } catch {
      toast.error('タスクの作成に失敗しました')
    }
  }

  const toggle = async (id: string) => {
    try {
      const res = await schedulerApi.toggle(id)
      setTasks(prev => prev.map(t => t.id === id ? { ...t, is_enabled: res.data.is_enabled } : t))
      toast.success(res.data.is_enabled ? '有効化しました' : '無効化しました')
    } catch {
      toast.error('変更に失敗しました')
    }
  }

  const remove = async (id: string) => {
    if (!confirm('このタスクを削除しますか？')) return
    try {
      await schedulerApi.delete(id)
      setTasks(prev => prev.filter(t => t.id !== id))
      toast.success('削除しました')
    } catch {
      toast.error('削除に失敗しました')
    }
  }

  const getPayloadFields = () => {
    switch (form.task_type) {
      case 'backup': return (
        <div>
          <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">バックアップ名（空=自動）</label>
          <input
            value={(() => { try { return JSON.parse(form.payload).name || '' } catch { return '' } })()}
            onChange={e => setForm(f => ({ ...f, payload: JSON.stringify({ name: e.target.value }) }))}
            placeholder="例: weekly-backup"
            className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none bg-white"
          />
        </div>
      )
      case 'command': return (
        <div>
          <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">コマンド</label>
          <input
            value={(() => { try { return JSON.parse(form.payload).command || '' } catch { return '' } })()}
            onChange={e => setForm(f => ({ ...f, payload: JSON.stringify({ command: e.target.value }) }))}
            placeholder="例: say Server maintenance in 5 minutes"
            className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none bg-white font-mono text-sm"
          />
        </div>
      )
      case 'broadcast': return (
        <div>
          <label className="block text-sm font-bold text-gray-700 dark:text-white mb-1">メッセージ</label>
          <input
            value={(() => { try { return JSON.parse(form.payload).message || '' } catch { return '' } })()}
            onChange={e => setForm(f => ({ ...f, payload: JSON.stringify({ message: e.target.value }) }))}
            placeholder="例: 定期メンテナンスのお知らせ"
            className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none bg-white"
          />
        </div>
      )
      default: return null
    }
  }

  return (
    <AppLayout title="タスクスケジューラ">
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Clock size={20} className="text-gray-500" />
            <h2 className="font-black text-gray-800 dark:text-white">スケジュールタスク ({tasks.length})</h2>
          </div>
          <button
            onClick={() => setShowCreate(true)}
            className="btn-puffy px-4 py-2.5 text-gray-700 font-bold flex items-center gap-2"
          >
            <Plus size={16} /> タスク追加
          </button>
        </div>

        {/* タスク一覧 */}
        {loading ? (
          <div className="text-center py-20 text-gray-400">読み込み中...</div>
        ) : tasks.length === 0 ? (
          <div className="card-puffy p-10 text-center text-gray-400">
            <Clock size={48} className="mx-auto mb-3 opacity-30" />
            <p className="font-semibold">スケジュールタスクがありません</p>
          </div>
        ) : (
          <div className="space-y-3">
            {tasks.map(task => {
              const serverName = servers.find(s => s.id === task.server_id)?.display_name
                || servers.find(s => s.id === task.server_id)?.name || '全サーバー'
              const typeInfo = TASK_TYPES.find(t => t.value === task.task_type)
              return (
                <motion.div
                  key={task.id}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={`card-puffy p-4 ${!task.is_enabled ? 'opacity-60' : ''}`}
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="font-black text-gray-800 dark:text-white truncate">{task.name}</h3>
                        <span className="text-xs bg-pastel-blue/20 text-blue-600 dark:text-blue-300 px-2 py-0.5 rounded-full font-semibold">
                          {typeInfo?.label || task.task_type}
                        </span>
                        {!task.is_enabled && (
                          <span className="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded-full">無効</span>
                        )}
                      </div>
                      <div className="text-sm text-gray-500 mt-1 space-y-0.5">
                        <p>🕐 <span className="font-mono">{task.cron_expression}</span> ・ 対象: {serverName}</p>
                        {task.last_run && (
                          <p className="text-xs text-gray-400">
                            最終実行: {format(new Date(task.last_run), 'yyyy/MM/dd HH:mm', { locale: ja })}
                          </p>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <button
                        onClick={() => toggle(task.id)}
                        className="p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface transition-colors"
                        title={task.is_enabled ? '無効化' : '有効化'}
                      >
                        {task.is_enabled
                          ? <ToggleRight size={22} className="text-green-500" />
                          : <ToggleLeft size={22} className="text-gray-400" />
                        }
                      </button>
                      <button
                        onClick={() => remove(task.id)}
                        className="p-2 rounded-xl hover:bg-red-50 dark:hover:bg-red-900/30 transition-colors text-red-400"
                        title="削除"
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </div>
                </motion.div>
              )
            })}
          </div>
        )}

        {/* タスク作成モーダル */}
        <AnimatePresence>
          {showCreate && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4"
              onClick={e => e.target === e.currentTarget && setShowCreate(false)}
            >
              <motion.div
                initial={{ scale: 0.9, y: 20 }}
                animate={{ scale: 1, y: 0 }}
                exit={{ scale: 0.9, y: 20 }}
                className="card-puffy p-6 w-full max-w-lg max-h-[90vh] overflow-y-auto"
              >
                <h3 className="font-black text-xl text-gray-800 dark:text-white mb-4">
                  ➕ スケジュールタスクを追加
                </h3>
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm font-bold mb-1 text-gray-700 dark:text-white">タスク名 *</label>
                    <input
                      value={form.name}
                      onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
                      placeholder="例: 毎日バックアップ"
                      className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-bold mb-1 text-gray-700 dark:text-white">タスク種別 *</label>
                    <select
                      value={form.task_type}
                      onChange={e => {
                        setForm(f => ({ ...f, task_type: e.target.value, payload: '{}' }))
                      }}
                      className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none bg-white"
                    >
                      {TASK_TYPES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
                    </select>
                  </div>
                  {form.task_type !== 'broadcast' && (
                    <div>
                      <label className="block text-sm font-bold mb-1 text-gray-700 dark:text-white">対象サーバー</label>
                      <select
                        value={form.server_id}
                        onChange={e => setForm(f => ({ ...f, server_id: e.target.value }))}
                        className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none bg-white"
                      >
                        <option value="">サーバーを選択</option>
                        {servers.map(s => (
                          <option key={s.id} value={s.id}>{s.display_name || s.name}</option>
                        ))}
                      </select>
                    </div>
                  )}
                  <div>
                    <label className="block text-sm font-bold mb-1 text-gray-700 dark:text-white">CRON式 *</label>
                    <input
                      value={form.cron_expression}
                      onChange={e => setForm(f => ({ ...f, cron_expression: e.target.value }))}
                      placeholder="例: 0 3 * * *"
                      className="w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white font-mono"
                    />
                    <div className="flex flex-wrap gap-2 mt-2">
                      {CRON_PRESETS.map(p => (
                        <button
                          key={p.value}
                          onClick={() => setForm(f => ({ ...f, cron_expression: p.value }))}
                          className="text-xs px-3 py-1 rounded-full bg-pastel-blue/20 text-blue-600 dark:text-blue-300 hover:bg-pastel-blue/40 transition-colors"
                        >
                          {p.label}
                        </button>
                      ))}
                    </div>
                  </div>
                  {getPayloadFields()}
                </div>
                <div className="flex gap-3 mt-6">
                  <button
                    onClick={create}
                    className="flex-1 btn-puffy py-3 text-gray-700 font-bold"
                  >
                    作成する
                  </button>
                  <button
                    onClick={() => setShowCreate(false)}
                    className="flex-1 py-3 rounded-2xl border-2 border-gray-300 text-gray-600 font-bold hover:bg-gray-50"
                  >
                    キャンセル
                  </button>
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </AppLayout>
  )
}
