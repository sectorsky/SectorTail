'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editor for pre-backup and post-backup lifecycle tasks and custom commands.
 * JA: バックアップ実行の事前・事後タスクおよび任意コマンドを設定するエディタコンポーネント。
 */
import { Sparkles } from 'lucide-react'
import Field, { INPUT_CLASS } from '@/components/ui/Field'
import { useI18n } from '@/contexts/I18nContext'
import { BackupTaskItem } from '@/types'

interface Props {
  label: string
  tasks: BackupTaskItem[]
  onChange: (tasks: BackupTaskItem[]) => void
  phase: 'pre' | 'post'
}

const START_MESSAGE = ['say [Backup] Starting...']
const FINISH_MESSAGE = ['say [Backup] Complete!']

type SelectedKind = 'none' | 'stop_server' | 'start_server' | 'restart_server' | 'command'

const SELECT_OPTIONS: SelectedKind[] = ['none', 'stop_server', 'start_server', 'restart_server', 'command']

/**
 * EN: Derives the UI presentation task kind and combined command text from task items.
 * JA: タスク一覧から UI 表示用のタスク種別と結合されたコマンド文字列を導出します。
 */
function deriveSelected(tasks: BackupTaskItem[]): { kind: SelectedKind; commandText: string } {
  const hasCommandEntry = tasks.some((task) => task.type === 'command')
  const commandLines = tasks
    .filter((task) => task.type === 'command')
    .map((task) => (task.command || '').trim())
    .filter(Boolean)
  const commandText = commandLines.join('\n')

  // EN: A server action wins over commands in a mixed list. JA: 混在している場合は、サーバーの操作を優先して表示する。
  const firstAction = tasks.find((task) => task.type && task.type !== 'command')
  if (firstAction && firstAction.type) {
    if (
      firstAction.type === 'stop_server' ||
      firstAction.type === 'start_server' ||
      firstAction.type === 'restart_server'
    ) {
      return { kind: firstAction.type, commandText }
    }
  }
  if (hasCommandEntry) {
    return { kind: 'command', commandText }
  }
  return { kind: 'none', commandText }
}

/**
 * EN: Sentinel task entry preserving command mode state when command text is empty.
 * JA: コマンド文字列が未入力でもコマンドモード状態を維持するための番兵タスク定義。
 */
const COMMAND_SENTINEL: BackupTaskItem = { type: 'command', command: '' }

export default function BackupTaskEditor({ label, tasks, onChange, phase }: Props) {
  const { t } = useI18n()
  const { kind, commandText } = deriveSelected(tasks)

  const applyCommandPreset = (lines: string[]) => {
    onChange(lines.map((command) => ({ type: 'command' as const, command })))
  }

  const optionLabel = (k: SelectedKind): string => {
    switch (k) {
      case 'none': return t('backup.task_none')
      case 'stop_server': return t('backup.task_stop')
      case 'start_server': return t('backup.task_start')
      case 'restart_server': return t('backup.task_restart')
      case 'command': return t('backup.task_command')
    }
  }

  const updateKind = (next: SelectedKind) => {
    if (next === 'none') {
      onChange([])
      return
    }
    if (next === 'command') {
      const lines = commandText
        .split('\n')
        .map((line) => line.trim())
        .filter(Boolean)
      if (lines.length === 0) {
        onChange([COMMAND_SENTINEL])
        return
      }
      onChange(lines.map((command) => ({ type: 'command' as const, command })))
      return
    }
    onChange([{ type: next }])
  }

  const updateCommandText = (value: string) => {
    const lines = value
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean)
    if (lines.length === 0) {
      onChange([COMMAND_SENTINEL])
      return
    }
    onChange(lines.map((command) => ({ type: 'command' as const, command })))
  }

  const preset = phase === 'post'
    ? { label: t('backup.task_preset_post_resume'), lines: FINISH_MESSAGE }
    : { label: t('backup.task_preset_pre_flush'), lines: START_MESSAGE }

  return (
    <div className="space-y-3 rounded-3xl bg-pastel-blue/15 p-4 dark:bg-dream-bg/60">
      <Field label={label}>
        <select value={kind} onChange={(event) => updateKind(event.target.value as SelectedKind)} className={INPUT_CLASS}>
          {SELECT_OPTIONS.map((option) => <option key={option} value={option}>{optionLabel(option)}</option>)}
        </select>
      </Field>
      {kind === 'command' && (
        <Field label={t('backup.task_command')} hint={t('backup.task_command_lines_hint')}>
          <textarea value={commandText} onChange={(event) => updateCommandText(event.target.value)} className={`${INPUT_CLASS} h-28 font-mono text-sm`} placeholder={t('backup.task_command_placeholder')} />
        </Field>
      )}
      <button type="button" onClick={() => applyCommandPreset(preset.lines)} className="btn-plain inline-flex min-h-10 items-center gap-2 px-3.5 text-sm">
        <Sparkles size={16} aria-hidden="true" /> {preset.label}
      </button>
    </div>
  )
}
