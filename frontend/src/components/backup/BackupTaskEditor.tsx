'use client'
/**
 * バックアップ事前/事後タスクエディタ。
 *
 * 修正 (今回):
 *  - 当初要件は「なし / サーバー停止 / サーバー起動 / サーバー再起動 / コマンドの実行」
 *    のうち **1 つだけ** 選択する形式 (single select)。
 *    旧実装はチェックボックス + コマンド入力で複数選択できてしまっていたため、
 *    `<select>` ベースの単一選択に変更し、
 *    「コマンドの実行」を選んだときだけ複数行テキストエリアを表示する。
 *  - 既存データ (配列) との後方互換: 配列の **先頭の有効値** を 1 件だけ採用し、
 *    残りは破棄する (ただし command の場合は複数行 → そのまま command タスクに集約)。
 *  - 出力データモデルは引き続き `BackupTaskItem[]` (バックエンド互換) だが、
 *      - none を選択 → 空配列 `[]`
 *      - stop_server / start_server / restart_server → `[{type}]`
 *      - command → `[{type:'command', command}, ...]` (1 行 1 コマンド)
 *  - 文言はすべて i18n キー (`t(...)`) 経由で描画。
 */
import { Sparkles, Terminal } from 'lucide-react'

import { BackupTaskItem } from '@/types'
import { useI18n } from '@/contexts/I18nContext'

interface Props {
  label: string
  tasks: BackupTaskItem[]
  onChange: (tasks: BackupTaskItem[]) => void
}

type SelectedKind = 'none' | 'stop_server' | 'start_server' | 'restart_server' | 'command'

const SELECT_OPTIONS: SelectedKind[] = ['none', 'stop_server', 'start_server', 'restart_server', 'command']

const INPUT =
  'w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-2.5 text-sm text-gray-700 outline-none focus:border-pastel-pink/60 dark:border-dream-border dark:bg-dream-bg dark:text-white'

/**
 * 旧来の `BackupTaskItem[]` (multiselect 想定) から、
 * 新しい single-select の状態 (`kind` + `commandText`) を導出する。
 *
 *  - 配列が空 / すべて空 → kind=none
 *  - 先頭が command → kind=command, commandText = すべての command の連結
 *  - それ以外 → kind = その先頭タスクの type
 *
 * これにより、複数選択されていた既存データは「先頭値」へ縮退する形でマイグレートされる。
 */
function deriveSelected(tasks: BackupTaskItem[]): { kind: SelectedKind; commandText: string } {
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
  if (commandLines.length > 0) {
    return { kind: 'command', commandText }
  }
  return { kind: 'none', commandText }
}

export default function BackupTaskEditor({ label, tasks, onChange }: Props) {
  const { t } = useI18n()
  const { kind, commandText } = deriveSelected(tasks)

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
      // 既存の command テキストがあれば残す。なければ空配列で開始。
      const lines = commandText
        .split('\n')
        .map((line) => line.trim())
        .filter(Boolean)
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
    onChange(lines.map((command) => ({ type: 'command' as const, command })))
  }

  return (
    <div className="space-y-3 rounded-[28px] border border-pastel-blue/30 bg-white/60 p-4 dark:border-dream-border dark:bg-dream-surface/70">
      <div>
        <p className="text-sm font-black text-gray-700 dark:text-white">{label}</p>
        <p className="text-xs text-gray-400">{t('backup.task_phase_hint')}</p>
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
