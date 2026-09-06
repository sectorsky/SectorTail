'use client'
/**
 * バックアップ事前/事後タスクエディタ。
 *
 * 当初要件:
 *  - `なし / サーバー停止 / サーバー起動 / サーバー再起動 / 任意のコマンド` の
 *    **1 つだけ** を選択する。
 *  - `任意のコマンド` を選んだ場合のみ複数行入力欄を表示し、1 行 1 コマンドを
 *    上から順番に実行する。
 *
 * 修正 (今回 / 不具合 ④):
 *  旧実装では「任意のコマンド (旧: シェルコマンド)」を選んでも、
 *  内部状態 (`tasks: BackupTaskItem[]`) が空配列のまま残り、`deriveSelected` が
 *  `kind=none` を返してしまっていた。結果として:
 *    1. select の表示は `なし` のまま固定
 *    2. textarea も出てこない
 *    3. 保存しても何もタスクが入らない
 *  根本原因は `updateKind('command')` 内で
 *    `onChange(commandText.split('\n').filter(Boolean).map(...))`
 *  をしており、`commandText` が空のときは空配列を emit してしまうこと。
 *
 *  本修正:
 *    - `command` が選ばれている事実を「sentinel エントリ」 `[{type:'command', command:''}]`
 *      として保持する。`deriveSelected` は `tasks.some(t => t.type === 'command')` で
 *      `command` モード判定する。
 *    - これにより、コマンドテキストが未入力でも `command` モードのまま留まり、
 *      textarea が表示され続ける。
 *    - `updateCommandText` も同様に、空入力では sentinel を残し、command モードを維持。
 *    - 文言は `任意のコマンド` (i18n キー: `backup.task_command`) に変更済み。
 *
 *  実行時:
 *    - 既存の `parse_tasks` (backend) は `command` 型かつ `command` フィールドが
 *      非空のときだけシェル実行するため、空コマンド sentinel は無視される。
 *    - 複数行は1行ずつ実行する仕様 (現実装) を維持。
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
 * 既存の `BackupTaskItem[]` から、UI が表示すべき `kind` と `commandText` を導出する。
 *
 *  - `command` 型のエントリが 1 つでもあれば → `kind='command'`、commandText は連結
 *  - server action が先頭にあれば → その種別を採用
 *  - それ以外 → `kind='none'`
 *
 * 修正ポイント:
 *   - 旧来は `commandLines.length > 0` (= 非空コマンドが 1 行以上) のときだけ
 *     `command` と判定していたため、選択直後の空配列状態で `none` に戻っていた。
 *   - 今回は `tasks.some(t => t.type === 'command')` で判定する。
 *     空文字 sentinel `{type:'command', command:''}` も `command` 扱いになる。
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
 * 修正: command モードを維持するための sentinel タスク。
 *       commandText が空のときでも 1 件入れておくことで、
 *       deriveSelected が `kind='command'` を返し続け、
 *       select 表示と textarea 表示が "なし" に戻らないようにする。
 */
const COMMAND_SENTINEL: BackupTaskItem = { type: 'command', command: '' }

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
