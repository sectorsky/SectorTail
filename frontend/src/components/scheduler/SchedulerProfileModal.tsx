import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import { X, Save, Settings, Clock, ListOrdered, Plus, Trash2, ArrowUp, ArrowDown } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  profile?: any
  serverId?: string
  servers: any[]
  backupProfiles: any[]
  onSave: (data: any) => void
  onClose: () => void
}

export default function SchedulerProfileModal({ profile, serverId, servers, backupProfiles, onSave, onClose }: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<'basic' | 'trigger' | 'tasks'>('basic')
  
  const [form, setForm] = useState({
    name: '',
    trigger_type: 'cron',
    trigger_config: '{"cron": "0 3 * * *"}',
    tasks: '[]',
    is_enabled: true
  })

  const[tasks, setTasks] = useState<any[]>([])
  const [cronExpr, setCronExpr] = useState('0 3 * * *')
  const [resourceConfig, setResourceConfig] = useState({ metric: 'cpu', threshold: 90 })

  useEffect(() => {
    if (profile) {
      setForm({
        name: profile.name,
        trigger_type: profile.trigger_type,
        trigger_config: profile.trigger_config,
        tasks: profile.tasks,
        is_enabled: profile.is_enabled
      })
      setTasks(JSON.parse(profile.tasks || '[]'))
      try {
        const cfg = JSON.parse(profile.trigger_config || '{}')
        if (profile.trigger_type === 'cron') setCronExpr(cfg.cron || '0 3 * * *')
        else setResourceConfig({ metric: cfg.metric || 'cpu', threshold: cfg.threshold || 90 })
      } catch {}
    }
  },[profile])

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    const trigger_config = form.trigger_type === 'cron' 
      ? JSON.stringify({ cron: cronExpr })
      : JSON.stringify(resourceConfig)
      
    onSave({
      ...form,
      trigger_config,
      tasks: JSON.stringify(tasks)
    })
  }

  const addTask = () => {
    setTasks([...tasks, { type: 'command', command: 'say Hello' }])
  }

  const updateTask = (index: number, data: any) => {
    const newTasks = [...tasks]
    newTasks[index] = { ...newTasks[index], ...data }
    setTasks(newTasks)
  }

  const removeTask = (index: number) => {
    setTasks(tasks.filter((_, i) => i !== index))
  }

  const moveTask = (index: number, dir: number) => {
    if (index + dir < 0 || index + dir >= tasks.length) return
    const newTasks = [...tasks]
    const temp = newTasks[index]
    newTasks[index] = newTasks[index + dir]
    newTasks[index + dir] = temp
    setTasks(newTasks)
  }

  const INPUT_CLS = "w-full px-4 py-2.5 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white focus:outline-none focus:border-pastel-blue bg-white"

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4" onClick={e => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }} className="card-puffy w-full max-w-2xl p-6 relative max-h-[90vh] flex flex-col">
        <button onClick={onClose} className="absolute top-4 right-4 p-2 rounded-xl hover:bg-gray-100 dark:hover:bg-dream-surface"><X size={18} /></button>
        <h2 className="text-xl font-black text-gray-800 dark:text-white mb-4">{profile ? t('scheduler.edit_profile') : t('scheduler.create_profile')}</h2>

        <div className="flex gap-2 mb-4 border-b border-pastel-blue/20 pb-2">
          <button type="button" onClick={() => setTab('basic')} className={`px-4 py-2 rounded-xl font-bold text-sm ${tab === 'basic' ? 'bg-pastel-blue text-blue-800' : 'text-gray-500 hover:bg-gray-100'}`}><Settings size={14} className="inline mr-1"/> {t('scheduler.tab_basic')}</button>
          <button type="button" onClick={() => setTab('trigger')} className={`px-4 py-2 rounded-xl font-bold text-sm ${tab === 'trigger' ? 'bg-pastel-blue text-blue-800' : 'text-gray-500 hover:bg-gray-100'}`}><Clock size={14} className="inline mr-1"/> {t('scheduler.tab_trigger')}</button>
          <button type="button" onClick={() => setTab('tasks')} className={`px-4 py-2 rounded-xl font-bold text-sm ${tab === 'tasks' ? 'bg-pastel-blue text-blue-800' : 'text-gray-500 hover:bg-gray-100'}`}><ListOrdered size={14} className="inline mr-1"/> {t('scheduler.tab_tasks')}</button>
        </div>

        <form onSubmit={submit} className="flex-1 overflow-y-auto pr-2 space-y-4">
          {tab === 'basic' && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('scheduler.profile_name')} *</label>
                <input required value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} className={INPUT_CLS} placeholder="Daily Maintenance" />
              </div>
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={form.is_enabled} onChange={e => setForm(f => ({ ...f, is_enabled: e.target.checked }))} className="w-4 h-4 accent-blue-500" />
                <span className="text-sm font-bold text-gray-700 dark:text-gray-300">{t('scheduler.enabled')}</span>
              </label>
            </div>
          )}

          {tab === 'trigger' && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-gray-500 mb-1">{t('scheduler.trigger_type')}</label>
                <select value={form.trigger_type} onChange={e => setForm(f => ({ ...f, trigger_type: e.target.value }))} className={INPUT_CLS}>
                  <option value="cron">CRON (Time based)</option>
                  <option value="resource">Resource (CPU/RAM)</option>
                </select>
              </div>
              
              {form.trigger_type === 'cron' ? (
                <div>
                  <label className="block text-xs font-bold text-gray-500 mb-1">CRON Expression</label>
                  <input value={cronExpr} onChange={e => setCronExpr(e.target.value)} className={`${INPUT_CLS} font-mono`} placeholder="0 3 * * *" />
                  <div className="flex flex-wrap gap-2 mt-2">
                    <button type="button" onClick={() => setCronExpr('0 3 * * *')} className="text-xs px-3 py-1 bg-gray-100 rounded-lg">Daily 3AM</button>
                    <button type="button" onClick={() => setCronExpr('0 * * * *')} className="text-xs px-3 py-1 bg-gray-100 rounded-lg">Hourly</button>
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-bold text-gray-500 mb-1">Metric</label>
                    <select value={resourceConfig.metric} onChange={e => setResourceConfig(r => ({ ...r, metric: e.target.value }))} className={INPUT_CLS}>
                      <option value="cpu">CPU Usage (%)</option>
                      <option value="ram">RAM Usage (MB)</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-gray-500 mb-1">Threshold</label>
                    <input type="number" value={resourceConfig.threshold} onChange={e => setResourceConfig(r => ({ ...r, threshold: Number(e.target.value) }))} className={INPUT_CLS} />
                  </div>
                </div>
              )}
            </div>
          )}

          {tab === 'tasks' && (
            <div className="space-y-3">
              {tasks.map((task, i) => (
                <div key={i} className="p-3 bg-pastel-blue/10 dark:bg-dream-surface rounded-2xl flex items-start gap-3">
                  <div className="flex flex-col gap-1 mt-1">
                    <button type="button" onClick={() => moveTask(i, -1)} disabled={i === 0} className="p-1 text-gray-400 hover:text-gray-600 disabled:opacity-30"><ArrowUp size={14}/></button>
                    <button type="button" onClick={() => moveTask(i, 1)} disabled={i === tasks.length - 1} className="p-1 text-gray-400 hover:text-gray-600 disabled:opacity-30"><ArrowDown size={14}/></button>
                  </div>
                  <div className="flex-1 space-y-2">
                    <div className="flex gap-2">
                      <select value={task.type} onChange={e => updateTask(i, { type: e.target.value })} className="flex-1 px-3 py-1.5 rounded-xl border-2 border-pastel-blue/40 text-sm focus:outline-none dark:bg-dream-bg dark:text-white">
                        <option value="command">Command</option>
                        <option value="start">Start Server</option>
                        <option value="stop">Stop Server</option>
                        <option value="restart">Restart Server</option>
                        <option value="backup">Backup</option>
                        <option value="wait">Wait</option>
                        <option value="broadcast">Broadcast</option>
                      </select>
                      {!serverId && task.type !== 'wait' && task.type !== 'broadcast' && (
                        <select value={task.server_id || ''} onChange={e => updateTask(i, { server_id: e.target.value })} className="flex-1 px-3 py-1.5 rounded-xl border-2 border-pastel-blue/40 text-sm focus:outline-none dark:bg-dream-bg dark:text-white">
                          <option value="">Select Server</option>
                          {servers.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
                        </select>
                      )}
                    </div>
                    {task.type === 'command' && <input value={task.command || ''} onChange={e => updateTask(i, { command: e.target.value })} placeholder="say Hello" className="w-full px-3 py-1.5 rounded-xl border-2 border-pastel-blue/40 text-sm font-mono dark:bg-dream-bg dark:text-white" />}
                    {task.type === 'wait' && <input type="number" value={task.seconds || 5} onChange={e => updateTask(i, { seconds: Number(e.target.value) })} placeholder="Seconds" className="w-full px-3 py-1.5 rounded-xl border-2 border-pastel-blue/40 text-sm dark:bg-dream-bg dark:text-white" />}
                    {task.type === 'broadcast' && <input value={task.message || ''} onChange={e => updateTask(i, { message: e.target.value })} placeholder="Message" className="w-full px-3 py-1.5 rounded-xl border-2 border-pastel-blue/40 text-sm dark:bg-dream-bg dark:text-white" />}
                    {task.type === 'backup' && (
                      <select value={task.profile_id || ''} onChange={e => updateTask(i, { profile_id: e.target.value })} className="w-full px-3 py-1.5 rounded-xl border-2 border-pastel-blue/40 text-sm dark:bg-dream-bg dark:text-white">
                        <option value="">Select Backup Profile</option>
                        {backupProfiles.filter(bp => !serverId || bp.server_id === serverId || bp.server_id === task.server_id).map(bp => <option key={bp.id} value={bp.id}>{bp.name}</option>)}
                      </select>
                    )}
                  </div>
                  <button type="button" onClick={() => removeTask(i)} className="p-2 text-red-400 hover:bg-red-50 rounded-xl"><Trash2 size={16}/></button>
                </div>
              ))}
              <button type="button" onClick={addTask} className="w-full py-2 border-2 border-dashed border-pastel-blue/50 rounded-2xl text-blue-500 font-bold flex items-center justify-center gap-2 hover:bg-pastel-blue/10">
                <Plus size={16} /> Add Task
              </button>
            </div>
          )}

          <div className="pt-4 flex gap-3 mt-auto">
            <button type="button" onClick={onClose} className="flex-1 py-3 rounded-2xl border-2 border-gray-200 text-gray-500 font-bold hover:bg-gray-50">{t('common.cancel')}</button>
            <button type="submit" className="flex-1 btn-puffy py-3 text-gray-700 font-bold"><Save size={16} className="inline mr-2"/>{t('common.save')}</button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
