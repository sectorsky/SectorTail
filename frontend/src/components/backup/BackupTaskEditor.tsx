'use client'
import { Sparkles, RotateCcw, Square, Play } from 'lucide-react'

import { BackupTaskItem } from '@/types'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  label: string
  tasks: BackupTaskItem[]
  onChange: (tasks: BackupTaskItem[]) => void
}

const BUTTON = 'rounded-2xl border-2 px-3 py-2 text-sm font-bold transition-all'

function hasTask(tasks: BackupTaskItem[], type: BackupTaskItem['type']) {
  return tasks.some((task) => task.type === type)
}

function commandsOf(tasks: BackupTaskItem[]) {
  return tasks.filter((task) => task.type === 'command').map((task) => task.command || '').filter(Boolean)
}

export default function BackupTaskEditor({ label, tasks, onChange }: Props) {
  const { t } = useI18n()
  const commands = commandsOf(tasks).join('\n')

  const toggle = (type: BackupTaskItem['type']) => {
    if (type === 'command') return
    if (hasTask(tasks, type)) {
      onChange(tasks.filter((task) => task.type !== type))
      return
    }
    onChange([...tasks.filter((task) => task.type !== type), { type }])
  }

  const updateCommands = (value: string) => {
    const base = tasks.filter((task) => task.type !== 'command')
    const next = value
      .split('\n')
      .map((command) => command.trim())
      .filter(Boolean)
      .map((command) => ({ type: 'command' as const, command }))
    onChange([...base, ...next])
  }

  const optionClass = (active: boolean) =>
    `${BUTTON} ${active
      ? 'border-pastel-pink/60 bg-gradient-to-r from-pastel-blue/40 to-pastel-pink/40 text-gray-800 dark:border-dream-neon-pink/60 dark:text-white'
      : 'border-pastel-blue/30 bg-white/70 text-gray-500 hover:border-pastel-pink/50 dark:border-dream-border dark:bg-dream-surface dark:text-gray-300'}`

  return (
    <div className="space-y-3 rounded-[28px] border border-pastel-blue/30 bg-white/60 p-4 dark:border-dream-border dark:bg-dream-surface/70">
      <div>
        <p className="text-sm font-black text-gray-700 dark:text-white">{label}</p>
        <p className="text-xs text-gray-400">{t('backup.task_phase_hint')}</p>
      </div>
      <div className="grid gap-2 sm:grid-cols-3">
        <button type="button" onClick={() => toggle('stop_server')} className={optionClass(hasTask(tasks, 'stop_server'))}>
          <Square size={14} className="mr-2 inline" />{t('backup.task_stop')}
        </button>
        <button type="button" onClick={() => toggle('start_server')} className={optionClass(hasTask(tasks, 'start_server'))}>
          <Play size={14} className="mr-2 inline" />{t('backup.task_start')}
        </button>
        <button type="button" onClick={() => toggle('restart_server')} className={optionClass(hasTask(tasks, 'restart_server'))}>
          <RotateCcw size={14} className="mr-2 inline" />{t('backup.task_restart')}
        </button>
      </div>
      <label className="block">
        <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
          <Sparkles size={12} className="mr-1 inline" />{t('backup.task_command')}
        </span>
        <textarea
          value={commands}
          onChange={(event) => updateCommands(event.target.value)}
          className="h-24 w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-3 font-mono text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white"
          placeholder={t('backup.task_command_placeholder')}
        />
      </label>
    </div>
  )
}
