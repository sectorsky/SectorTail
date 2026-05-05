/**
 * スケジューラのタスクリスト編集 UI。
 * 既存実装と同等のタスク (start/stop/restart/command/backup/wait/broadcast) を編集する。
 */
'use client'
import { ArrowDown, ArrowUp, Plus, Trash2 } from 'lucide-react'
import { useMemo } from 'react'
import { useI18n } from '@/contexts/I18nContext'
import { schedulerTaskNeedsServer, schedulerTaskTypeOptions } from '@/lib/schedulerUi'

export type SchedulerTask = {
  type: string
  command?: string
  server_id?: string
  profile_id?: string
  seconds?: number
  message?: string
}

interface Props {
  tasks: SchedulerTask[]
  servers: any[]
  backupProfiles: any[]
  serverId?: string
  onChange: (next: SchedulerTask[]) => void
}

const INPUT_CLS =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2 text-sm text-gray-700 outline-none focus:border-pastel-blue dark:border-dream-border dark:bg-dream-surface dark:text-white'
const ICON_BTN =
  'flex h-9 w-9 items-center justify-center rounded-2xl text-gray-500 transition hover:-translate-y-0.5 hover:bg-pastel-blue/20 disabled:opacity-30 dark:text-gray-300 dark:hover:bg-dream-bg'

export default function SchedulerTaskList({ tasks, servers, backupProfiles, serverId, onChange }: Props) {
  const { t } = useI18n()
  const taskOptions = useMemo(() => schedulerTaskTypeOptions(t), [t])

  const update = (idx: number, patch: Partial<SchedulerTask>) =>
    onChange(tasks.map((task, i) => (i === idx ? { ...task, ...patch } : task)))
  const remove = (idx: number) => onChange(tasks.filter((_, i) => i !== idx))
  const move = (idx: number, dir: number) => {
    if (idx + dir < 0 || idx + dir >= tasks.length) return
    const next = tasks.slice()
    ;[next[idx], next[idx + dir]] = [next[idx + dir], next[idx]]
    onChange(next)
  }
  const add = () => onChange([...tasks, { type: 'command', command: 'say Hello' }])

  const backupForTask = (task: SchedulerTask) =>
    backupProfiles.filter((bp) => !serverId || bp.server_id === serverId || bp.server_id === task.server_id)

  return (
    <div className="space-y-2">
      {tasks.map((task, idx) => (
        <div
          key={`${task.type}-${idx}`}
          className="flex items-start gap-2 rounded-2xl bg-gradient-to-br from-pastel-blue/15 via-white to-pastel-pink/15 p-3 dark:from-dream-bg dark:via-dream-surface dark:to-dream-bg"
        >
          <div className="flex flex-col gap-1">
            <button type="button" onClick={() => move(idx, -1)} disabled={idx === 0} className={ICON_BTN}>
              <ArrowUp size={14} />
            </button>
            <button type="button" onClick={() => move(idx, 1)} disabled={idx === tasks.length - 1} className={ICON_BTN}>
              <ArrowDown size={14} />
            </button>
          </div>
          <div className="flex-1 space-y-2">
            <div className="flex flex-col gap-2 lg:flex-row">
              <select
                value={task.type}
                onChange={(e) => update(idx, { type: e.target.value })}
                className={`${INPUT_CLS} lg:flex-1`}
              >
                {taskOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              {!serverId && schedulerTaskNeedsServer(task.type) && (
                <select
                  value={task.server_id || ''}
                  onChange={(e) => update(idx, { server_id: e.target.value })}
                  className={`${INPUT_CLS} lg:flex-1`}
                >
                  <option value="">{t('scheduler.select_server')}</option>
                  {servers.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              )}
            </div>
            {task.type === 'command' && (
              <input
                value={task.command || ''}
                onChange={(e) => update(idx, { command: e.target.value })}
                className={`${INPUT_CLS} font-mono`}
                placeholder={t('scheduler.command_placeholder')}
              />
            )}
            {task.type === 'wait' && (
              <input
                type="number"
                value={task.seconds || 5}
                onChange={(e) => update(idx, { seconds: Number(e.target.value) })}
                className={INPUT_CLS}
                placeholder={t('scheduler.wait_seconds_placeholder')}
              />
            )}
            {task.type === 'broadcast' && (
              <input
                value={task.message || ''}
                onChange={(e) => update(idx, { message: e.target.value })}
                className={INPUT_CLS}
                placeholder={t('scheduler.broadcast_placeholder')}
              />
            )}
            {task.type === 'backup' && (
              <select
                value={task.profile_id || ''}
                onChange={(e) => update(idx, { profile_id: e.target.value })}
                className={INPUT_CLS}
              >
                <option value="">{t('scheduler.select_backup_profile')}</option>
                {backupForTask(task).map((bp) => (
                  <option key={bp.id} value={bp.id}>
                    {bp.name}
                  </option>
                ))}
              </select>
            )}
          </div>
          <button
            type="button"
            onClick={() => remove(idx)}
            className="rounded-2xl px-2 py-1 text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10"
          >
            <Trash2 size={16} />
          </button>
        </div>
      ))}
      {tasks.length === 0 && (
        <div className="rounded-2xl border-2 border-dashed border-pastel-blue/30 px-4 py-6 text-center text-xs text-gray-400 dark:border-dream-border">
          {t('scheduler.no_tasks')}
        </div>
      )}
      <button
        type="button"
        onClick={add}
        className="flex w-full items-center justify-center gap-2 rounded-2xl border border-white/70 bg-gradient-to-r from-pastel-blue via-pastel-pink to-pastel-yellow px-4 py-2 text-xs font-black text-slate-700 hover:-translate-y-0.5 dark:border-white/10 dark:from-[#35406d] dark:via-[#5c4f93] dark:to-[#3a88b8] dark:text-white"
      >
        <Plus size={14} /> {t('scheduler.add_task')}
      </button>
    </div>
  )
}
