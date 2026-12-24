'use client'
// Copyright (C) 2026 SectorSky
// SPDX-License-Identifier: GPL-3.0-or-later

/**
 * EN: Edition-aware quick console commands and localStorage-persisted user command macros bar.
 * JA: サーバー種別に応じたクイックコマンドおよびブラウザ保存型ユーザーマクロ登録・実行バー。
 */

import { useEffect, useMemo, useState } from 'react'
import { Plus, X } from 'lucide-react'

import { useI18n } from '@/contexts/I18nContext'
import { isProxyServerType } from '@/lib/serverTypes'

const CHIP =
  'min-h-10 rounded-full border-2 border-pastel-blue/60 bg-white px-4 text-sm font-bold text-gray-700 hover:bg-pastel-blue/20 disabled:opacity-50 dark:border-dream-border dark:bg-dream-surface dark:text-gray-100'
const FIELD =
  'min-h-11 rounded-2xl border-2 border-pastel-blue/50 bg-white px-3.5 text-sm font-semibold text-gray-800 dark:border-dream-border dark:bg-dream-surface dark:text-white'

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

function getEditionPresets(serverType: string): Array<{ labelKey: string; command: string }> {
  const st = (serverType || '').toLowerCase()
  if (st === 'bedrock') {
    return [
      { labelKey: 'console.quick_list', command: 'list' },
      { labelKey: 'console.quick_save_hold', command: 'save hold' },
      { labelKey: 'console.quick_save_resume', command: 'save resume' },
      { labelKey: 'console.quick_day', command: 'time set day' },
      { labelKey: 'console.quick_clear_weather', command: 'weather clear' },
    ]
  }
  if (isProxyServerType(st)) {
    if (st === 'velocity') {
      return [
        { labelKey: 'console.quick_plugins', command: 'velocity plugins' },
        { labelKey: 'console.quick_glist', command: 'glist' },
        { labelKey: 'console.quick_end', command: 'end' },
      ]
    }
    if (st === 'waterdogpe') {
      return [
        { labelKey: 'console.quick_list', command: 'wd list' },
        { labelKey: 'console.quick_end', command: 'end' },
      ]
    }
    if (st === 'geyser_standalone') {
      return [
        { labelKey: 'console.quick_version', command: 'geyser version' },
        { labelKey: 'console.quick_stop', command: 'geyser stop' },
      ]
    }
    return [
      { labelKey: 'console.quick_glist', command: 'glist' },
      { labelKey: 'console.quick_reload', command: 'greload' },
      { labelKey: 'console.quick_end', command: 'end' },
    ]
  }
  const common = [
    { labelKey: 'console.quick_list', command: 'list' },
    { labelKey: 'console.quick_save_all', command: 'save-all' },
    { labelKey: 'console.quick_day', command: 'time set day' },
    { labelKey: 'console.quick_clear_weather', command: 'weather clear' },
    { labelKey: 'console.quick_whitelist_list', command: 'whitelist list' },
  ]
  if (st === 'paper' || st === 'purpur' || st === 'folia') {
    common.push({ labelKey: 'console.quick_tps', command: 'tps' })
  } else if (st === 'forge' || st === 'neoforge') {
    common.push({ labelKey: 'console.quick_tps', command: 'forge tps' })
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
    <div className="shrink-0 space-y-2.5">
      <div className="flex flex-wrap items-center gap-2">
        {presets.map((preset) => (
          <button key={preset.command} type="button" disabled={!canSend} onClick={() => onRunCommand(preset.command)} title={preset.command} className={CHIP}>
            {t(preset.labelKey)}
          </button>
        ))}
        {macros.map((macro) => (
          <span key={macro.id} className="inline-flex min-h-10 items-center overflow-hidden rounded-full border-2 border-pastel-pink bg-pastel-pink/25 text-sm font-bold text-gray-800 dark:border-dream-neon-pink/50 dark:bg-dream-neon-pink/15 dark:text-white">
            <button type="button" disabled={!canSend} onClick={() => onRunCommand(macro.command)} title={macro.command} className="min-h-10 pl-4 pr-1 disabled:opacity-50">{macro.label}</button>
            <button
              type="button"
              onClick={() => saveMacros(macros.filter((item) => item.id !== macro.id))}
              aria-label={t('console.remove_macro', { name: macro.label })}
              className="inline-flex min-h-10 min-w-9 items-center justify-center text-gray-600 hover:text-red-600 dark:text-gray-200"
            >
              <X size={15} aria-hidden="true" />
            </button>
          </span>
        ))}
        <button type="button" aria-expanded={adding} onClick={() => setAdding((value) => !value)} className="inline-flex min-h-10 items-center gap-1.5 rounded-full px-3 text-sm font-bold text-blue-700 hover:bg-pastel-blue/20 dark:text-dream-neon-blue">
          <Plus size={16} aria-hidden="true" /> {t('console.add_macro')}
        </button>
      </div>

      {adding && (
        <form onSubmit={handleAddMacro} className="flex flex-wrap items-center gap-2.5 rounded-3xl bg-pastel-blue/15 p-3.5 dark:bg-dream-bg/60">
          <input value={labelInput} onChange={(e) => setLabelInput(e.target.value)} placeholder={t('console.macro_label_placeholder')} aria-label={t('console.macro_label_placeholder')} maxLength={32} className={`${FIELD} w-full sm:w-44`} />
          <input value={cmdInput} onChange={(e) => setCmdInput(e.target.value)} placeholder={t('console.macro_command_placeholder')} aria-label={t('console.macro_command_placeholder')} className={`${FIELD} min-w-0 flex-1 basis-48 font-mono`} />
          <button type="button" onClick={() => setAdding(false)} className="btn-plain min-h-11 px-4 text-sm">{t('common.cancel')}</button>
          <button type="submit" disabled={!cmdInput.trim()} className="btn-puffy min-h-11 px-5 text-sm">{t('common.save')}</button>
        </form>
      )}
    </div>
  )
}
