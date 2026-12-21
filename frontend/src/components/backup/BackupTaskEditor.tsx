'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Editor for pre-backup and post-backup lifecycle tasks and custom commands.
 * JA: バックアップ実行の事前・事後タスクおよび任意コマンドを設定するエディタコンポーネント。
 */
import { Sparkles, Terminal } from 'lucide-react'

import { BackupTaskItem } from '@/types'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  label: string
  tasks: BackupTaskItem[]
  onChange: (tasks: BackupTaskItem[]) => void
  phase?: 'pre' | 'post'
}

const PRE_FLUSH_COMMANDS = ['say [Backup] Starting...', 'save-off', 'save-all flush']
const POST_RESUME_COMMANDS = ['save-on', 'say [Backup] Complete!']

type SelectedKind = 'none' | 'stop_server' | 'start_server' | 'restart_server' | 'command'

const SELECT_OPTIONS: SelectedKind[] = ['none', 'stop_server', 'start_server', 'restart_server', 'command']

const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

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

  // 最初の non-command を優先 (server actions が混ざっていても先頭に拾う)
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
      // 修正: 既存 commandText がなくても、command モードを保持するため
      //       sentinel を 1 件入れる。空コマンドはバックエンドの parse_tasks で無視される。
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
    // server action は単一エントリのみ
    onChange([{ type: next }])
  }

  const updateCommandText = (value: string) => {
    const lines = value
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean)
    if (lines.length === 0) {
      // 修正: 全部消されても command モードは維持する
      onChange([COMMAND_SENTINEL])
      return
    }
    onChange(lines.map((command) => ({ type: 'command' as const, command })))
  }

  return (
    <div className="space-y-3 rounded-[28px] border border-pastel-blue/30 bg-white/60 p-4 dark:border-dream-border dark:bg-dream-surface/70">
      <div>
        <p className="text-sm font-black text-gray-700 dark:text-white">{label}</p>
        <p className="text-xs text-gray-400">{t('backup.task_phase_hint')}</p>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {phase !== 'post' && (
          <button
            type="button"
            onClick={() => applyCommandPreset(PRE_FLUSH_COMMANDS)}
            className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
          >
            <Sparkles size={11} className="text-pastel-pink dark:text-dream-neon-pink" />
            <span>{t('backup.task_preset_pre_flush')}</span>
          </button>
        )}
        {phase !== 'pre' && (
          <button
            type="button"
            onClick={() => applyCommandPreset(POST_RESUME_COMMANDS)}
            className="inline-flex items-center gap-1 rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-[10.5px] font-bold text-gray-700 hover:bg-pastel-blue/15 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
          >
            <Sparkles size={11} className="text-pastel-pink dark:text-dream-neon-pink" />
            <span>{t('backup.task_preset_post_resume')}</span>
          </button>
        )}
      </div>

      <label className="block">
        <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
          <Sparkles size={12} className="mr-1 inline" />
          {t('backup.task_select_label')}
        </span>
        <select
          value={kind}
          onChange={(event) => updateKind(event.target.value as SelectedKind)}
          className={INPUT}
        >
          {SELECT_OPTIONS.map((option) => (
            <option key={option} value={option}>
              {optionLabel(option)}
            </option>
          ))}
        </select>
      </label>

      {kind === 'command' && (
        <label className="block">
          <span className="mb-1 block text-xs font-bold text-gray-500 dark:text-gray-300">
            <Terminal size={12} className="mr-1 inline" />
            {t('backup.task_command')}
          </span>
          <textarea
            value={commandText}
            onChange={(event) => updateCommandText(event.target.value)}
            className="h-28 w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-3 font-mono text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white"
            placeholder={t('backup.task_command_placeholder')}
          />
          <p className="mt-1 text-[11px] text-gray-400">{t('backup.task_command_lines_hint')}</p>
        </label>
      )}
    </div>
  )
}
