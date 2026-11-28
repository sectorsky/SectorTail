'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Edition-aware quick console commands and localStorage-persisted user command macros bar.
 * JA: サーバー種別に応じたクイックコマンドおよびブラウザ保存型ユーザーマクロ登録・実行バー。
 */

import { useEffect, useMemo, useState } from 'react'
import { Plus, Terminal, X } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { isProxyServerType } from '@/lib/serverTypes'

interface QuickCommandBarProps {
  serverId: string
  serverType: string
  canSend: boolean
  onRunCommand: (command: string) => void
}

interface UserMacro {
  id: string
  label: string
  command: string
}

function getEditionPresets(serverType: string): Array<{ labelKey: string; fallback: string; command: string }> {
  const st = (serverType || '').toLowerCase()
  if (st === 'bedrock') {
    return [
      { labelKey: 'console.quick_list', fallback: 'list', command: 'list' },
      { labelKey: 'console.quick_save_hold', fallback: 'save hold', command: 'save hold' },
      { labelKey: 'console.quick_save_resume', fallback: 'save resume', command: 'save resume' },
      { labelKey: 'console.quick_day', fallback: 'day', command: 'time set day' },
      { labelKey: 'console.quick_clear_weather', fallback: 'clear weather', command: 'weather clear' },
    ]
  }
  if (isProxyServerType(st)) {
    if (st === 'velocity') {
      return [
        { labelKey: 'console.quick_plugins', fallback: 'velocity plugins', command: 'velocity plugins' },
        { labelKey: 'console.quick_glist', fallback: 'glist', command: 'glist' },
        { labelKey: 'console.quick_end', fallback: 'end', command: 'end' },
      ]
    }
    if (st === 'waterdogpe') {
      return [
        { labelKey: 'console.quick_list', fallback: 'list', command: 'wd list' },
        { labelKey: 'console.quick_end', fallback: 'end', command: 'end' },
      ]
    }
    if (st === 'geyser_standalone') {
      return [
        { labelKey: 'console.quick_version', fallback: 'geyser version', command: 'geyser version' },
        { labelKey: 'console.quick_stop', fallback: 'geyser stop', command: 'geyser stop' },
      ]
    }
    return [
      { labelKey: 'console.quick_glist', fallback: 'glist', command: 'glist' },
      { labelKey: 'console.quick_reload', fallback: 'greload', command: 'greload' },
      { labelKey: 'console.quick_end', fallback: 'end', command: 'end' },
    ]
  }
  const common = [
    { labelKey: 'console.quick_list', fallback: 'list', command: 'list' },
    { labelKey: 'console.quick_save_all', fallback: 'save-all', command: 'save-all' },
    { labelKey: 'console.quick_day', fallback: 'time set day', command: 'time set day' },
    { labelKey: 'console.quick_clear_weather', fallback: 'weather clear', command: 'weather clear' },
    { labelKey: 'console.quick_whitelist_list', fallback: 'whitelist list', command: 'whitelist list' },
  ]
  if (st === 'paper' || st === 'purpur' || st === 'folia') {
    common.push({ labelKey: 'console.quick_tps', fallback: 'tps', command: 'tps' })
  } else if (st === 'forge' || st === 'neoforge') {
    common.push({ labelKey: 'console.quick_tps', fallback: 'forge tps', command: 'forge tps' })
  }
  return common
}

export default function QuickCommandBar({ serverId, serverType, canSend, onRunCommand }: QuickCommandBarProps) {
  const { t } = useI18n()
  const storageKey = `sectortail_console_macros_${serverId}`
  const [macros, setMacros] = useState<UserMacro[]>([])
  const [adding, setAdding] = useState(false)
  const [labelInput, setLabelInput] = useState('')
  const [cmdInput, setCmdInput] = useState('')

  useEffect(() => {
    try {
      const raw = localStorage.getItem(storageKey)
      if (raw) {
        const parsed = JSON.parse(raw)
        if (Array.isArray(parsed)) setMacros(parsed)
      }
    } catch {
      setMacros([])
    }
  }, [storageKey])

  const saveMacros = (next: UserMacro[]) => {
    setMacros(next)
    try {
      localStorage.setItem(storageKey, JSON.stringify(next))
    } catch { /* ignore storage quota errors */ }
  }

  const presets = useMemo(() => getEditionPresets(serverType), [serverType])

  const handleAddMacro = (e: React.FormEvent) => {
    e.preventDefault()
    const command = cmdInput.trim()
    if (!command) return
    const label = labelInput.trim() || command.slice(0, 24)
    saveMacros([...macros, { id: `${Date.now()}`, label, command }])
    setLabelInput('')
    setCmdInput('')
    setAdding(false)
  }

  return (
    <div className="card-puffy shrink-0 space-y-2 px-3.5 py-2.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="inline-flex items-center gap-1 text-xs font-black text-gray-500 dark:text-gray-300">
          <Terminal size={13} className="text-pastel-blue" />
          <span>{t('console.quick_commands')}</span>
        </span>
        {presets.map((preset) => (
          <button
            key={preset.command}
            type="button"
            disabled={!canSend}
            onClick={() => onRunCommand(preset.command)}
            title={preset.command}
            className="rounded-xl border border-pastel-blue/35 bg-white px-2.5 py-1 text-xs font-bold text-gray-700 transition-colors hover:bg-pastel-blue/20 disabled:opacity-45 dark:border-dream-border dark:bg-dream-bg dark:text-gray-200"
          >
            {t(preset.labelKey) === preset.labelKey ? preset.fallback : t(preset.labelKey)}
          </button>
        ))}

        {macros.map((macro) => (
          <span
            key={macro.id}
            className="inline-flex items-center overflow-hidden rounded-xl border border-pastel-pink/40 bg-pastel-pink/15 text-xs font-bold text-gray-700 dark:border-dream-neon-pink/40 dark:bg-dream-neon-pink/15 dark:text-gray-100"
          >
            <button
              type="button"
              disabled={!canSend}
              onClick={() => onRunCommand(macro.command)}
              title={macro.command}
              className="px-2.5 py-1 hover:bg-pastel-pink/25 disabled:opacity-45"
            >
              {macro.label}
            </button>
            <button
              type="button"
              onClick={() => saveMacros(macros.filter((m) => m.id !== macro.id))}
              aria-label={t('common.delete')}
              className="px-1.5 py-1 text-gray-400 hover:text-red-500"
            >
              <X size={11} />
            </button>
          </span>
        ))}

        <button
          type="button"
          onClick={() => setAdding((v) => !v)}
          className="inline-flex items-center gap-1 rounded-xl border border-dashed border-pastel-blue/60 px-2.5 py-1 text-xs font-bold text-blue-600 hover:bg-pastel-blue/10 dark:border-dream-border dark:text-dream-neon-blue"
        >
          <Plus size={12} />
          <span>{t('console.add_macro')}</span>
        </button>
      </div>

      {adding && (
        <form onSubmit={handleAddMacro} className="flex flex-wrap items-center gap-2 border-t border-pastel-blue/20 pt-2 dark:border-dream-border">
          <input
            value={labelInput}
            onChange={(e) => setLabelInput(e.target.value)}
            placeholder={t('console.macro_label_placeholder')}
            maxLength={32}
            className="w-36 rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 text-xs font-semibold focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white"
          />
          <input
            value={cmdInput}
            onChange={(e) => setCmdInput(e.target.value)}
            placeholder={t('console.macro_command_placeholder')}
            className="min-w-[180px] flex-1 rounded-xl border border-pastel-blue/40 bg-white px-2.5 py-1 font-mono text-xs font-semibold focus:outline-none dark:border-dream-border dark:bg-dream-bg dark:text-white"
          />
          <button type="submit" disabled={!cmdInput.trim()} className="btn-puffy px-3 py-1 text-xs font-bold text-gray-700 disabled:opacity-45">
            {t('common.save')}
          </button>
          <button type="button" onClick={() => setAdding(false)} className="px-2 py-1 text-xs font-bold text-gray-400 hover:text-gray-600">
            {t('common.cancel')}
          </button>
        </form>
      )}
    </div>
  )
}
