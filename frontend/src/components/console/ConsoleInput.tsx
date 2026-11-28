'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Interactive console command input bar with Tab completion and per-server persistent history navigation.
 * JA: Tab 補完とサーバー別 localStorage コマンド履歴を備えた対話型コンソール入力バー。
 */

import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowDown, ArrowUp, Send } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { isProxyServerType } from '@/lib/serverTypes'

interface Props {
  serverId?: string
  serverType?: string
  onlinePlayers?: string[]
  onSendCommand: (cmd: string) => void
  connected: boolean
  canSend?: boolean
}

const JAVA_COMMANDS = [
  'list', 'say', 'tell', 'kick', 'ban', 'ban-ip', 'pardon', 'pardon-ip', 'op', 'deop',
  'whitelist', 'time', 'weather', 'difficulty', 'gamemode', 'gamerule', 'tp', 'give',
  'save-all', 'save-on', 'save-off', 'stop', 'tps', 'seed', 'kill',
]
const BEDROCK_COMMANDS = [
  'list', 'say', 'kick', 'whitelist', 'allowlist', 'op', 'deop', 'time', 'weather',
  'difficulty', 'gamemode', 'gamerule', 'tp', 'give', 'save', 'stop',
]
const PROXY_COMMANDS = ['glist', 'end', 'stop', 'alert', 'send', 'greload', 'velocity', 'wd', 'geyser']

export default function ConsoleInput({
  serverId,
  serverType = 'vanilla',
  onlinePlayers = [],
  onSendCommand,
  connected,
  canSend,
}: Props) {
  const { t } = useI18n()
  const storageKey = serverId ? `sectortail_console_hist_${serverId}` : null
  const [cmd, setCmd] = useState('')
  const [cmdHistory, setCmdHistory] = useState<string[]>([])
  const [historyIdx, setHistoryIdx] = useState(-1)
  const completionRef = useRef<{ matches: string[]; index: number; tokenStart: number } | null>(null)
  const isInteractive = canSend ?? connected

  useEffect(() => {
    if (!storageKey) return
    try {
      const raw = localStorage.getItem(storageKey)
      if (raw) {
        const parsed = JSON.parse(raw)
        if (Array.isArray(parsed)) setCmdHistory(parsed.filter((v): v is string => typeof v === 'string').slice(0, 100))
      }
    } catch {
      setCmdHistory([])
    }
  }, [storageKey])

  const knownCommands = useMemo(() => {
    if ((serverType || '').toLowerCase() === 'bedrock') return BEDROCK_COMMANDS
    if (isProxyServerType(serverType)) return PROXY_COMMANDS
    return JAVA_COMMANDS
  }, [serverType])

  const persistHistory = (next: string[]) => {
    setCmdHistory(next)
    if (!storageKey) return
    try {
      localStorage.setItem(storageKey, JSON.stringify(next.slice(0, 100)))
    } catch { /* ignore storage quota errors */ }
  }

  const sendCommand = (e: React.FormEvent) => {
    e.preventDefault()
    const trimmed = cmd.trim()
    if (!trimmed || !isInteractive) return
    onSendCommand(trimmed)
    const deduped = [trimmed, ...cmdHistory.filter((item) => item !== trimmed)].slice(0, 100)
    persistHistory(deduped)
    setHistoryIdx(-1)
    completionRef.current = null
    setCmd('')
  }

  const handleTabComplete = () => {
    if (!isInteractive) return
    if (completionRef.current && completionRef.current.matches.length > 0) {
      const nextIdx = (completionRef.current.index + 1) % completionRef.current.matches.length
      completionRef.current.index = nextIdx
      const prefix = cmd.slice(0, completionRef.current.tokenStart)
      setCmd(prefix + completionRef.current.matches[nextIdx])
      return
    }
    const lastSpace = cmd.lastIndexOf(' ')
    const tokenStart = lastSpace === -1 ? 0 : lastSpace + 1
    const needle = cmd.slice(tokenStart).toLowerCase()
    const pool = tokenStart === 0 ? [...knownCommands, ...onlinePlayers] : onlinePlayers
    const matches = Array.from(new Set(pool)).filter((item) => item.toLowerCase().startsWith(needle))
    if (matches.length === 0) return
    completionRef.current = { matches, index: 0, tokenStart }
    setCmd(cmd.slice(0, tokenStart) + matches[0])
  }

  const navigateHistory = (dir: 'up' | 'down') => {
    completionRef.current = null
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

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Tab') {
      e.preventDefault()
      handleTabComplete()
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      navigateHistory('up')
    } else if (e.key === 'ArrowDown') {
      e.preventDefault()
      navigateHistory('down')
    }
  }

  return (
    <div className="shrink-0 space-y-2">
      <form onSubmit={sendCommand} className="flex gap-2 sm:gap-3">
        <div className="relative flex min-w-0 flex-1 items-center">
          <input
            value={cmd}
            onChange={(e) => {
              completionRef.current = null
              setCmd(e.target.value)
            }}
            onKeyDown={handleKeyDown}
            placeholder={t('console.command_placeholder')}
            disabled={!isInteractive}
            className="w-full rounded-2xl border-2 border-pastel-blue/40 bg-white px-4 py-3 pr-20 font-mono font-semibold focus:border-pastel-blue focus:outline-none disabled:opacity-60 dark:border-dream-border dark:bg-dream-surface dark:text-white"
          />
          <div className="absolute right-2 flex gap-1">
            <button
              type="button"
              onClick={() => navigateHistory('up')}
              disabled={!isInteractive || cmdHistory.length === 0}
              className="rounded-lg bg-gray-100 p-1.5 text-gray-500 transition-colors hover:bg-pastel-blue/30 disabled:opacity-30 dark:bg-gray-800"
              title={t('console.history_prev')}
              aria-label={t('console.history_prev')}
            >
              <ArrowUp size={16} />
            </button>
            <button
              type="button"
              onClick={() => navigateHistory('down')}
              disabled={!isInteractive || cmdHistory.length === 0}
              className="rounded-lg bg-gray-100 p-1.5 text-gray-500 transition-colors hover:bg-pastel-blue/30 disabled:opacity-30 dark:bg-gray-800"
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
          className="btn-puffy flex items-center gap-2 rounded-2xl px-4 py-3 font-bold text-gray-700 disabled:opacity-50 sm:px-6"
        >
          <Send size={16} /> <span className="hidden sm:inline">{t('common.send')}</span>
        </button>
      </form>
      <p className="pl-2 text-xs text-gray-400">{t('console.history_hint')}</p>
    </div>
  )
}
