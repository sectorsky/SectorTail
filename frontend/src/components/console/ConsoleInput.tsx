'use client'

/**
 * EN: Interactive console command input bar with command history navigation.
 * JA: コマンド履歴ナビゲーションを備えた対話型コンソールコマンド入力バー。
 */
import { useState } from 'react'
import { Send, ArrowUp, ArrowDown } from 'lucide-react'
import { useI18n } from '@/contexts/I18nContext'

/**
 * EN: Props for ConsoleInput component.
 * JA: ConsoleInput コンポーネントのプロパティ定義。
 */
interface Props {
  onSendCommand: (cmd: string) => void
  connected: boolean
  /**
   * EN: Overrides input availability so running servers accept REST commands during HTTP polling fallback.
   * JA: HTTP ポーリング待機中でも稼働中サーバーへ REST 経由でコマンド送信できるよう入力可否を上書きする。
   */
  canSend?: boolean
}

export default function ConsoleInput({ onSendCommand, connected, canSend }: Props) {
  const { t } = useI18n()
  const [cmd, setCmd] = useState('')
  const [cmdHistory, setCmdHistory] = useState<string[]>([])
  const [historyIdx, setHistoryIdx] = useState(-1)
  const isInteractive = canSend ?? connected

  const sendCommand = (e: React.FormEvent) => {
    e.preventDefault()
    const trimmed = cmd.trim()
    if (!trimmed || !isInteractive) return
    onSendCommand(trimmed)
    setCmdHistory(prev => [trimmed, ...prev.slice(0, 49)])
    setHistoryIdx(-1)
    setCmd('')
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowUp') {
      e.preventDefault()
      navigateHistory('up')
    } else if (e.key === 'ArrowDown') {
      e.preventDefault()
      navigateHistory('down')
    }
  }

  const navigateHistory = (dir: 'up' | 'down') => {
    if (dir === 'up') {
      const idx = Math.min(historyIdx + 1, cmdHistory.length - 1)
      setHistoryIdx(idx)
      setCmd(cmdHistory[idx] || '')
    } else {
      const idx = Math.max(historyIdx - 1, -1)
      setHistoryIdx(idx)
      setCmd(idx === -1 ? '' : cmdHistory[idx] || '')
    }
  }

  return (
    <div className="space-y-2">
      <form onSubmit={sendCommand} className="flex gap-2 sm:gap-3">
        <div className="flex-1 relative flex items-center">
          <input
            value={cmd}
            onChange={e => setCmd(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={t('console.command_placeholder')}
            disabled={!isInteractive}
            className="w-full px-4 py-3 pr-20 rounded-2xl border-2 border-pastel-blue/40 dark:border-dream-border dark:bg-dream-surface dark:text-white font-mono font-semibold focus:outline-none focus:border-pastel-blue bg-white disabled:opacity-60"
          />
          {/* EN: Accessible command history navigation buttons. JA: 履歴ナビゲーションボタン。 */}
          <div className="absolute right-2 flex gap-1">
            <button
              type="button"
              onClick={() => navigateHistory('up')}
              disabled={!isInteractive || cmdHistory.length === 0}
              className="p-1.5 rounded-lg bg-gray-100 dark:bg-gray-800 text-gray-500 hover:bg-pastel-blue/30 disabled:opacity-30 transition-colors"
              title={t('console.history_prev')}
              aria-label={t('console.history_prev')}
            >
              <ArrowUp size={16} />
            </button>
            <button
              type="button"
              onClick={() => navigateHistory('down')}
              disabled={!isInteractive || cmdHistory.length === 0}
              className="p-1.5 rounded-lg bg-gray-100 dark:bg-gray-800 text-gray-500 hover:bg-pastel-blue/30 disabled:opacity-30 transition-colors"
              title={t('console.history_next')}
              aria-label={t('console.history_next')}
            >
              <ArrowDown size={16} />
            </button>
          </div>
        </div>
        <button
          type="submit"
          disabled={!isInteractive || !cmd.trim()}
          className="px-4 sm:px-6 py-3 btn-puffy text-gray-700 font-bold rounded-2xl flex items-center gap-2 disabled:opacity-50"
        >
          <Send size={16} /> <span className="hidden sm:inline">{t('common.send')}</span>
        </button>
      </form>
      <p className="text-xs text-gray-400 pl-2">{t('console.history_hint')}</p>
    </div>
  )
}
