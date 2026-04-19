import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { X, Save, Settings, Clock, ListOrdered, Plus, Trash2, ArrowUp, ArrowDown } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { schedulerTaskNeedsServer, schedulerTaskTypeOptions } from '@/lib/schedulerUi'

interface Props {
  profile?: any
  serverId?: string
  servers: any[]
  backupProfiles: any[]
  onSave: (data: any) => void
  onClose: () => void
}

type SchedulerTask = {
  type: string
  command?: string
  server_id?: string
  profile_id?: string
  seconds?: number
  message?: string
}

const INPUT_CLS = 'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'
const TAB_ACTIVE = 'bg-gradient-to-r from-pastel-blue to-pastel-pink text-gray-800 shadow-btn dark:text-white'
const TAB_IDLE = 'bg-white/70 text-gray-500 hover:bg-pastel-blue/20 dark:bg-dream-surface dark:text-gray-300'
const ICON_BTN = 'flex h-10 w-10 items-center justify-center rounded-2xl text-gray-500 transition hover:-translate-y-0.5 hover:bg-pastel-blue/20 disabled:opacity-30 dark:text-gray-300 dark:hover:bg-dream-bg'
const ACTION_BTN = 'flex h-11 w-11 items-center justify-center rounded-2xl border border-white/60 bg-white/80 text-gray-500 shadow-sm transition hover:-translate-y-0.5 hover:bg-pastel-blue/20 dark:border-white/10 dark:bg-dream-bg/80 dark:text-gray-200 dark:hover:bg-dream-surface'

export default function SchedulerProfileModal({ profile, serverId, servers, backupProfiles, onSave, onClose }: Props) {
  const { t } = useI18n()
  const [tab, setTab] = useState<'basic' | 'trigger' | 'tasks'>('basic')
  const [form, setForm] = useState({
    name: '',
    trigger_type: 'cron',
    trigger_config: '{"cron": "0 3 * * *"}',
    tasks: '[]',
    is_enabled: true,
  })
  const [tasks, setTasks] = useState<SchedulerTask[]>([])
  const [cronExpr, setCronExpr] = useState('0 3 * * *')
  const [resourceConfig, setResourceConfig] = useState({ metric: 'cpu', threshold: 90 })

  useEffect(() => {
    if (!profile) {
      setForm({
        name: '',
        trigger_type: 'cron',
        trigger_config: '{"cron": "0 3 * * *"}',
        tasks: '[]',
        is_enabled: true,
      })
      setTasks([])
      setCronExpr('0 3 * * *')
      setResourceConfig({ metric: 'cpu', threshold: 90 })
      return
    }

    setForm({
      name: profile.name,
      trigger_type: profile.trigger_type,
      trigger_config: profile.trigger_config,
      tasks: profile.tasks,
      is_enabled: profile.is_enabled,
    })
    setTasks(JSON.parse(profile.tasks || '[]'))
    try {
      const cfg = JSON.parse(profile.trigger_config || '{}')
      if (profile.trigger_type === 'cron') setCronExpr(cfg.cron || '0 3 * * *')
      else setResourceConfig({ metric: cfg.metric || 'cpu', threshold: cfg.threshold || 90 })
    } catch {}
  }, [profile])

  const taskOptions = useMemo(() => schedulerTaskTypeOptions(t), [t])

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    const trigger_config = form.trigger_type === 'cron'
      ? JSON.stringify({ cron: cronExpr })
      : JSON.stringify(resourceConfig)

    onSave({
      ...form,
      trigger_config,
      tasks: JSON.stringify(tasks),
    })
  }

  const addTask = () => {
    setTasks((prev) => [...prev, { type: 'command', command: 'say Hello' }])
  }

  const updateTask = (index: number, data: Partial<SchedulerTask>) => {
    setTasks((prev) => prev.map((task, taskIndex) => (taskIndex === index ? { ...task, ...data } : task)))
  }

  const removeTask = (index: number) => {
    setTasks((prev) => prev.filter((_, taskIndex) => taskIndex !== index))
  }

  const moveTask = (index: number, dir: number) => {
    if (index + dir < 0 || index + dir >= tasks.length) return
    const next = [...tasks]
    const temp = next[index]
    next[index] = next[index + dir]
    next[index + dir] = temp
    setTasks(next)
  }

  const getBackupProfilesForTask = (task: SchedulerTask) => backupProfiles.filter((bp) => !serverId || bp.server_id === serverId || bp.server_id === task.server_id)

  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4 backdrop-blur-sm" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <motion.div initial={{ scale: 0.9, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, y: 20 }} className="card-puffy relative flex max-h-[90vh] w-full max-w-3xl flex-col p-6">
        <button onClick={onClose} className="absolute right-4 top-4 rounded-2xl p-2 text-gray-400 transition hover:bg-white/70 dark:hover:bg-dream-surface"><X size={18} /></button>
        <h2 className="mb-4 text-xl font-black text-gray-800 dark:text-white">{profile ? t('scheduler.edit_profile') : t('scheduler.create_profile')}</h2>

        <div className="mb-4 flex flex-wrap gap-2 border-b border-pastel-blue/20 pb-3 dark:border-dream-border">
          <button type="button" onClick={() => setTab('basic')} className={`rounded-2xl px-4 py-2 text-sm font-black transition ${tab === 'basic' ? TAB_ACTIVE : TAB_IDLE}`}><Settings size={14} className="mr-1 inline" /> {t('scheduler.tab_basic')}</button>
          <button type="button" onClick={() => setTab('trigger')} className={`rounded-2xl px-4 py-2 text-sm font-black transition ${tab === 'trigger' ? TAB_ACTIVE : TAB_IDLE}`}><Clock size={14} className="mr-1 inline" /> {t('scheduler.tab_trigger')}</button>
          <button type="button" onClick={() => setTab('tasks')} className={`rounded-2xl px-4 py-2 text-sm font-black transition ${tab === 'tasks' ? TAB_ACTIVE : TAB_IDLE}`}><ListOrdered size={14} className="mr-1 inline" /> {t('scheduler.tab_tasks')}</button>
        </div>

        <form onSubmit={submit} className="flex-1 space-y-4 overflow-y-auto pr-2">
          {tab === 'basic' && (
            <div className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.profile_name')} *</label>
                <input required value={form.name} onChange={(e) => setForm((prev) => ({ ...prev, name: e.target.value }))} className={INPUT_CLS} placeholder={t('scheduler.profile_name_placeholder')} />
              </div>
              <label className="flex cursor-pointer items-center gap-3 rounded-[24px] border border-pastel-blue/30 bg-white/70 px-4 py-3 text-sm font-bold text-gray-700 dark:border-dream-border dark:bg-dream-surface dark:text-gray-200">
                <input type="checkbox" checked={form.is_enabled} onChange={(e) => setForm((prev) => ({ ...prev, is_enabled: e.target.checked }))} className="h-5 w-5 accent-pink-500" />
                <span>{t('scheduler.enabled')}</span>
              </label>
            </div>
          )}

          {tab === 'trigger' && (
            <div className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.trigger_type')}</label>
                <select value={form.trigger_type} onChange={(e) => setForm((prev) => ({ ...prev, trigger_type: e.target.value }))} className={INPUT_CLS}>
                  <option value="cron">{t('scheduler.trigger_type_cron')}</option>
                  <option value="resource">{t('scheduler.trigger_type_resource')}</option>
                </select>
              </div>

              {form.trigger_type === 'cron' ? (
                <div>
                  <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.cron_label')}</label>
                  <input value={cronExpr} onChange={(e) => setCronExpr(e.target.value)} className={`${INPUT_CLS} font-mono`} placeholder="0 3 * * *" />
                  <div className="mt-2 flex flex-wrap gap-2">
                    <button type="button" onClick={() => setCronExpr('0 3 * * *')} className="rounded-2xl bg-pastel-blue/15 px-3 py-2 text-xs font-black text-gray-700 transition hover:bg-pastel-blue/30 dark:bg-dream-surface dark:text-gray-200">{t('scheduler.preset_daily_3am')}</button>
                    <button type="button" onClick={() => setCronExpr('0 * * * *')} className="rounded-2xl bg-pastel-pink/15 px-3 py-2 text-xs font-black text-gray-700 transition hover:bg-pastel-pink/30 dark:bg-dream-surface dark:text-gray-200">{t('scheduler.preset_hourly')}</button>
                  </div>
                </div>
              ) : (
                <div className="grid gap-3 md:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.resource_metric')}</label>
                    <select value={resourceConfig.metric} onChange={(e) => setResourceConfig((prev) => ({ ...prev, metric: e.target.value }))} className={INPUT_CLS}>
                      <option value="cpu">{t('scheduler.resource_metric_cpu')}</option>
                      <option value="ram">{t('scheduler.resource_metric_ram')}</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-bold text-gray-500">{t('scheduler.resource_threshold')}</label>
                    <input type="number" value={resourceConfig.threshold} onChange={(e) => setResourceConfig((prev) => ({ ...prev, threshold: Number(e.target.value) }))} className={INPUT_CLS} />
                  </div>
                </div>
              )}
            </div>
          )}

          {tab === 'tasks' && (
            <div className="space-y-3">
              {tasks.map((task, index) => (
                <div key={`${task.type}-${index}`} className="flex items-start gap-3 rounded-[28px] bg-gradient-to-br from-pastel-blue/15 via-white to-pastel-pink/15 p-4 dark:from-dream-bg dark:via-dream-surface dark:to-dream-bg">
                  <div className="mt-1 flex flex-col gap-2">
                    <button type="button" onClick={() => moveTask(index, -1)} disabled={index === 0} className={ICON_BTN}><ArrowUp size={16} /></button>
                    <button type="button" onClick={() => moveTask(index, 1)} disabled={index === tasks.length - 1} className={ICON_BTN}><ArrowDown size={16} /></button>
                  </div>
                  <div className="flex-1 space-y-2">
                    <div className="flex flex-col gap-2 lg:flex-row">
                      <select value={task.type} onChange={(e) => updateTask(index, { type: e.target.value })} className={`${INPUT_CLS} lg:flex-1`}>
                        {taskOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
                      </select>
                      {!serverId && schedulerTaskNeedsServer(task.type) && (
                        <select value={task.server_id || ''} onChange={(e) => updateTask(index, { server_id: e.target.value })} className={`${INPUT_CLS} lg:flex-1`}>
                          <option value="">{t('scheduler.select_server')}</option>
                          {servers.map((server) => <option key={server.id} value={server.id}>{server.name}</option>)}
                        </select>
                      )}
                    </div>
                    {task.type === 'command' && <input value={task.command || ''} onChange={(e) => updateTask(index, { command: e.target.value })} placeholder={t('scheduler.command_placeholder')} className={`${INPUT_CLS} font-mono`} />}
                    {task.type === 'wait' && <input type="number" value={task.seconds || 5} onChange={(e) => updateTask(index, { seconds: Number(e.target.value) })} placeholder={t('scheduler.wait_seconds_placeholder')} className={INPUT_CLS} />}
                    {task.type === 'broadcast' && <input value={task.message || ''} onChange={(e) => updateTask(index, { message: e.target.value })} placeholder={t('scheduler.broadcast_placeholder')} className={INPUT_CLS} />}
                    {task.type === 'backup' && (
                      <select value={task.profile_id || ''} onChange={(e) => updateTask(index, { profile_id: e.target.value })} className={INPUT_CLS}>
                        <option value="">{t('scheduler.select_backup_profile')}</option>
                        {getBackupProfilesForTask(task).map((backupProfile) => <option key={backupProfile.id} value={backupProfile.id}>{backupProfile.name}</option>)}
                      </select>
                    )}
                  </div>
                  <button type="button" onClick={() => removeTask(index)} className={`${ACTION_BTN} text-red-400 hover:bg-red-50 dark:text-red-300 dark:hover:bg-red-500/10`} title={t('common.delete')}>
                    <Trash2 size={18} />
                  </button>
                </div>
              ))}
              {tasks.length === 0 && <div className="rounded-[28px] border-2 border-dashed border-pastel-blue/30 px-4 py-10 text-center text-sm text-gray-400 dark:border-dream-border">{t('scheduler.no_tasks')}</div>}
              <button type="button" onClick={addTask} className="flex w-full items-center justify-center gap-2 rounded-[24px] border border-white/70 bg-gradient-to-r from-pastel-blue via-pastel-pink to-pastel-yellow px-4 py-3 text-sm font-black text-slate-700 shadow-[0_12px_24px_rgba(255,182,193,0.25)] transition hover:-translate-y-0.5 dark:border-white/10 dark:from-[#35406d] dark:via-[#5c4f93] dark:to-[#3a88b8] dark:text-white">
                <Plus size={18} /> {t('scheduler.add_task')}
              </button>
            </div>
          )}

          <div className="mt-auto flex gap-3 pt-4">
            <button type="button" onClick={onClose} className="flex-1 rounded-2xl border-2 border-gray-200 py-3 font-bold text-gray-500 transition hover:bg-gray-50">{t('common.cancel')}</button>
            <button type="submit" className="btn-puffy flex-1 py-3 font-bold text-gray-700"><Save size={16} className="mr-2 inline" />{t('common.save')}</button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  )
}
